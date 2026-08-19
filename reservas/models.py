from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        CONFIRMED = "confirmed", "Confirmada"
        CANCELLED = "cancelled", "Cancelada"
        COMPLETED = "completed", "Completada"
        NO_SHOW = "no-show", "No se presentó"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    activity = models.CharField(max_length=120, default="Cambio de aceite")
    customer = models.CharField(max_length=120, blank=True)
    vehicle = models.CharField(max_length=120, blank=True)
    mechanic = models.CharField(max_length=80, blank=True)
    is_blocked = models.BooleanField(default=False)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    guests = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True)
    idempotency_key = models.CharField(max_length=80, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-starts_at"]
        indexes = [
            models.Index(fields=["mechanic", "starts_at", "ends_at"]),
            models.Index(fields=["user", "status"]),
        ]

    def clean(self):
        if not self.starts_at or not self.ends_at:
            return
        if self.ends_at <= self.starts_at:
            raise ValidationError("La hora de término debe ser posterior al inicio.")
        if self.status not in {self.Status.CANCELLED, self.Status.NO_SHOW}:
            conflict = Reservation.objects.filter(
                mechanic=self.mechanic,
                starts_at__lt=self.ends_at,
                ends_at__gt=self.starts_at,
            ).exclude(status__in=[self.Status.CANCELLED, self.Status.NO_SHOW])
            if self.pk:
                conflict = conflict.exclude(pk=self.pk)
            if conflict.exists():
                raise ValidationError("El recurso ya está reservado en ese horario.")

    def cancel(self):
        if self.status in {self.Status.COMPLETED, self.Status.NO_SHOW}:
            raise ValidationError("Esta reserva ya no se puede cancelar.")
        self.status = self.Status.CANCELLED
        self.cancelled_at = timezone.now()
        self.save(update_fields=["status", "cancelled_at", "updated_at"])


class ReservationEvent(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=60)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
