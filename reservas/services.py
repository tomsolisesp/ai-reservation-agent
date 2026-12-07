"""All writes share a resource lock, ownership checks and audit events."""

from contextlib import contextmanager
from datetime import datetime
import hashlib, threading
from django.db import connection, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Reservation, ReservationEvent

_local_lock = threading.RLock()


def times(start, end):
    def parse(value):
        if not isinstance(value, (str, datetime)):
            raise ValidationError("Use ISO timestamps with a timezone offset")
        dt = (
            value
            if isinstance(value, datetime)
            else datetime.fromisoformat(value.replace("Z", "+00:00"))
        )
        if timezone.is_naive(dt):
            raise ValidationError("Use ISO timestamps with a timezone offset")
        return dt

    start, end = parse(start), parse(end)
    if end <= start or start <= timezone.now():
        raise ValidationError("Choose a future start and a later end")
    if (end - start).total_seconds() > 8 * 3600:
        raise ValidationError("Maximum booking length is 8 hours")
    return start, end


@contextmanager
def resource_lock(mechanic):
    # SQLite serialization is process-local; production must use PostgreSQL.
    with _local_lock, transaction.atomic():
        if connection.vendor == "postgresql":
            key = int.from_bytes(
                hashlib.sha256(mechanic.encode()).digest()[:8], "big", signed=True
            )
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])
        yield


def create(user, data, key):
    if not key or len(key) > 80:
        raise ValidationError("Idempotency key is required (up to 80 characters)")
    mechanic = str(data.get("mechanic", "")).strip()
    if not mechanic or len(mechanic) > 80:
        raise ValidationError("Choose a mechanic")
    start, end = times(data["starts_at"], data["ends_at"])
    with resource_lock(mechanic):
        existing = Reservation.objects.filter(idempotency_key=key).first()
        if existing:
            if existing.user_id != user.pk:
                raise ValidationError("Idempotency key already used")
            if (
                existing.mechanic != mechanic
                or existing.starts_at != start
                or existing.ends_at != end
            ):
                raise ValidationError("Idempotency key belongs to a different request")
            return existing
        allowed = {
            k: data[k]
            for k in ("activity", "customer", "vehicle", "guests", "notes")
            if k in data
        }
        reservation = Reservation(
            user=user,
            mechanic=mechanic,
            starts_at=start,
            ends_at=end,
            idempotency_key=key,
            status=Reservation.Status.CONFIRMED,
            **allowed,
        )
        reservation.full_clean()
        reservation.save()
        ReservationEvent.objects.create(
            reservation=reservation,
            event_type="reservation.created",
            to_status=reservation.status,
        )
        return reservation


def cancel(user, pk):
    reservation = Reservation.objects.get(pk=pk, user=user)
    with resource_lock(reservation.mechanic):
        reservation = Reservation.objects.select_for_update().get(pk=pk, user=user)
        if reservation.status == Reservation.Status.CANCELLED:
            return reservation
        old = reservation.status
        reservation.cancel()
        ReservationEvent.objects.create(
            reservation=reservation,
            event_type="reservation.cancelled",
            from_status=old,
            to_status=reservation.status,
        )
        return reservation


def update(user, pk, data):
    reservation = Reservation.objects.get(pk=pk, user=user)
    with resource_lock(reservation.mechanic):
        reservation = Reservation.objects.select_for_update().get(pk=pk, user=user)
        start, end = times(
            data.get("starts_at", reservation.starts_at),
            data.get("ends_at", reservation.ends_at),
        )
        reservation.starts_at, reservation.ends_at = start, end
        for k in ("guests", "notes"):
            if k in data:
                setattr(reservation, k, data[k])
        reservation.full_clean()
        reservation.save()
        ReservationEvent.objects.create(
            reservation=reservation,
            event_type="reservation.updated",
            to_status=reservation.status,
        )
        return reservation


def available(mechanic, start, end):
    start, end = times(start, end)
    return (
        not Reservation.objects.filter(
            mechanic=mechanic, starts_at__lt=end, ends_at__gt=start
        )
        .exclude(status__in=["cancelled", "no-show"])
        .exists()
    )
