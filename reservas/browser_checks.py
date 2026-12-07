"""Real Chromium/Django flow; only the LLM transport is controlled."""
import json
from concurrent.futures import ThreadPoolExecutor
from django.db import connections
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect
from .models import Reservation

class BrowserFlow(StaticLiveServerTestCase):
    def test_login_clarify_availability_confirm_cancel(self):
        get_user_model().objects.create_user("browser-user", password="browser-only-password")
        start = timezone.now() + timedelta(days=14)
        details = {"mechanic": "Ana", "activity": "Service", "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat()}
        proposed = {"action": "create"}
        def response(*args, **kwargs):
            from unittest.mock import MagicMock
            r = MagicMock()
            r.__enter__.return_value.read.return_value = json.dumps({"choices": [{"message": {"tool_calls": [{"function": {"name": "reservation_request", "arguments": json.dumps(proposed)}}]}}]}).encode()
            return r
        def db(call):
            def run():
                try: return call()
                finally: connections.close_all()
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(run).result()
        with patch("reservas.agent.urlopen", side_effect=response), sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.goto(self.live_server_url + "/assistant/")
            expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
            page.locator("input[name=username]").fill("browser-user")
            page.locator("input[name=password]").fill("browser-only-password")
            page.get_by_role("button", name="Sign in").click()
            def ask(text):
                page.get_by_label("What do you need?").fill(text)
                page.get_by_role("button", name="Check request").click()
            ask("Book a service")
            expect(page.get_by_role("status")).to_contain_text("Please send the complete request")
            expect(page.get_by_role("button", name="Confirm this change")).to_have_count(0)
            self.assertEqual(db(lambda: Reservation.objects.count()), 0)
            proposed.update(action="availability", **details)
            ask("Check Ana's availability")
            expect(page.get_by_role("status")).to_contain_text("This time is available.")
            proposed["action"] = "create"
            ask("Book Ana for this service")
            expect(page.get_by_role("button", name="Confirm this change")).to_be_visible()
            self.assertEqual(db(lambda: Reservation.objects.count()), 0)
            page.get_by_role("button", name="Confirm this change").click()
            expect(page.get_by_role("status")).to_contain_text("confirmed")
            reservation = db(lambda: Reservation.objects.get())
            proposed.clear(); proposed.update(action="cancel", reservation_id=reservation.pk)
            ask("Cancel my reservation")
            expect(page.get_by_role("button", name="Confirm this change")).to_be_visible()
            db(lambda: reservation.refresh_from_db()); self.assertEqual(reservation.status, "confirmed")
            page.get_by_role("button", name="Confirm this change").click()
            expect(page.get_by_role("status")).to_contain_text("cancelled")
            db(lambda: reservation.refresh_from_db()); self.assertEqual(reservation.status, "cancelled")
            browser.close()
