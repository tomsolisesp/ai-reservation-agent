from django import forms
from django.utils import timezone
from .models import Reservation


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ("activity", "customer", "vehicle", "mechanic", "starts_at", "ends_at", "guests", "notes")
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "notes": forms.Textarea(attrs={"rows": 3, "placeholder": "Añade un detalle opcional"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")

    def clean(self):
        cleaned = super().clean()
        starts_at = cleaned.get("starts_at")
        ends_at = cleaned.get("ends_at")
        if starts_at and timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at)
            cleaned["starts_at"] = starts_at
        if ends_at and timezone.is_naive(ends_at):
            ends_at = timezone.make_aware(ends_at)
            cleaned["ends_at"] = ends_at
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", "La hora de término debe ser posterior al inicio.")
        if starts_at and starts_at < timezone.now():
            self.add_error("starts_at", "La reserva debe comenzar en el futuro.")
        return cleaned
