from datetime import timedelta
from unittest.mock import patch
import json
from django.test import TestCase, TransactionTestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core import signing
from django.core.exceptions import ValidationError
from . import services, agent
from .models import Reservation


class BookingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("alice", password="test-only")
        self.other = get_user_model().objects.create_user("bob", password="test-only")
        start = timezone.now() + timedelta(days=10)
        self.data = {
            "mechanic": "Ana",
            "activity": "Service",
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
        }

    def test_authentication(self):
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_idempotency(self):
        a = services.create(self.user, self.data, "one")
        b = services.create(self.user, self.data, "one")
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(a.events.count(), 1)

    def test_overlap(self):
        services.create(self.user, self.data, "one")
        with self.assertRaises(ValidationError):
            services.create(self.other, self.data, "two")

    def test_cancellation_releases_slot(self):
        a = services.create(self.user, self.data, "one")
        services.cancel(self.user, a.pk)
        services.create(self.other, self.data, "two")
        self.assertEqual(Reservation.objects.count(), 2)

    def test_cross_user_access(self):
        a = services.create(self.user, self.data, "one")
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.delete("/api/reservas/" + str(a.pk)).status_code, 404
        )

    def test_confirmation_required(self):
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.post(
                "/api/agent/confirm",
                data=json.dumps({"confirmed": False}),
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(Reservation.objects.count(), 0)

    def test_signed_confirmation(self):
        token = signing.dumps(
            {
                "user_id": self.user.pk,
                "nonce": "one",
                "data": {"action": "create", **self.data},
            },
            salt="reservation-confirm",
        )
        with self.assertRaises(ValidationError):
            agent.confirm(self.other, token)
        a = agent.confirm(self.user, token)
        self.assertEqual(agent.confirm(self.user, token).pk, a.pk)
        with self.assertRaises(signing.BadSignature):
            agent.confirm(self.user, token + "x")

    def test_bad_dates(self):
        with self.assertRaises(ValidationError):
            services.times("2020-01-01T10:00:00", "2020-01-01T11:00:00")

    def test_missing_fields_ask_for_clarification(self):
        response = {"choices": [{"message": {"tool_calls": [{"function": {
            "name": "reservation_request", "arguments": json.dumps({"action": "create", "activity": "Service"})
        }}]}}]}
        with patch("reservas.agent.urlopen") as mock:
            mock.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
            result = agent.propose(self.user, "Book a service")
        self.assertEqual(result["status"], "clarification")
        self.assertEqual(set(result["missing_fields"]), {"mechanic", "starts_at", "ends_at"})
        self.assertNotIn("confirmation_token", result)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_nonstaff_login_and_health(self):
        self.assertFalse(self.user.is_staff)
        self.assertEqual(self.client.get("/health/").status_code, 200)
        response = self.client.post("/accounts/login/", {"username": "alice", "password": "test-only"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/assistant/").status_code, 200)

    def test_llm_only_proposes(self):
        response = {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "reservation_request",
                                    "arguments": json.dumps(
                                        {"action": "create", **self.data}
                                    ),
                                }
                            }
                        ]
                    }
                }
            ]
        }
        with patch("reservas.agent.urlopen") as mock:
            mock.return_value.__enter__.return_value.read.return_value = json.dumps(
                response
            ).encode()
            result = agent.propose(self.user, "Book this slot")
        self.assertEqual(result["status"], "confirmation_required")
        self.assertEqual(Reservation.objects.count(), 0)


class ConcurrencyTests(TransactionTestCase):
    def test_competing_writes(self):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import close_old_connections, connections

        user = get_user_model().objects.create_user("concurrent")
        start = timezone.now() + timedelta(days=10)
        data = {
            "mechanic": "Alex",
            "activity": "Service",
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
        }

        def reserve(key):
            close_old_connections()
            try:
                services.create(user, data, key)
                return True
            except ValidationError:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(reserve, ["first", "second"]))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(Reservation.objects.count(), 1)
