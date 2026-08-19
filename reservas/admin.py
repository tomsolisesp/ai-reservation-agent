from django.contrib import admin
from .models import Reservation, ReservationEvent


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("activity", "customer", "mechanic", "starts_at", "ends_at", "status")
    list_filter = ("status", "mechanic")
    search_fields = ("idempotency_key", "user__username", "activity", "customer", "vehicle")
    readonly_fields = ("created_at", "updated_at", "cancelled_at")


admin.site.register(ReservationEvent)
