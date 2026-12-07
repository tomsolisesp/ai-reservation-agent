from django.urls import path
from . import views, agent_views

urlpatterns = [
    path("assistant/", agent_views.chat, name="assistant"),
    path("api/agent/propose", agent_views.propose),
    path("api/agent/confirm", agent_views.confirm),
    path("", views.dashboard, name="dashboard"),
    path("reservas/nueva/", views.create_reservation, name="create_reservation"),
    path("reservas/<int:reservation_id>/cancelar/", views.cancel_reservation, name="cancel_reservation"),
    path("disponibilidad/", views.availability, name="availability"),
    path("calendario/", views.calendar_view, name="calendar"),
    path("api/reservas", views.reservations_api, name="reservations_api"),
    path("api/reservas/<int:reservation_id>", views.reservation_api, name="reservation_api"),
    path("api/reservas/<int:reservation_id>/estado", views.reservation_status_api, name="reservation_status_api"),
    path("api/disponibilidad", views.availability_api, name="availability_api"),
]
