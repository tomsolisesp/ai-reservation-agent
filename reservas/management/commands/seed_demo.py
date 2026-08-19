from datetime import datetime
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from reservas.models import Reservation, ReservationEvent


class Command(BaseCommand):
    help = "Carga la agenda demo del taller mecánico."

    def handle(self, *args, **options):
        user, _ = get_user_model().objects.get_or_create(username="demo", defaults={"email": "demo@reservas.local"})
        if Reservation.objects.filter(user=user).exists():
            self.stdout.write("La agenda demo ya existe; no se reemplazan datos existentes.")
            return
        ReservationEvent.objects.filter(reservation__user=user).delete()
        Reservation.objects.filter(user=user).delete()

        records = [
            (10, "08:00", "10:00", "Afinación mayor", "Marta Ríos", "Nissan Versa 2019", "Rubén", "confirmed"),
            (10, "11:00", "12:00", "Cambio de aceite", "Julio Paz", "Chevrolet Aveo 2021", "Iván", "pending"),
            (10, "14:00", "16:00", "Frenos delanteros", "Ana Cordero", "Kia Rio 2020", "Karla", "confirmed"),
            (11, "09:00", "10:00", "Diagnóstico eléctrico", "Óscar Lemus", "VW Jetta 2016", "Iván", "pending"),
            (11, "10:00", "13:00", "Suspensión completa", "Beatriz Núñez", "Ford Ranger 2018", "Rubén", "confirmed"),
            (11, "15:00", "16:00", "Alineación y balanceo", "Diego Salinas", "Mazda 3 2022", "Karla", "confirmed"),
            (12, "08:00", "12:00", "Cambio de clutch", "Renata Vega", "Toyota Hilux 2017", "Rubén", "confirmed"),
            (12, "13:00", "14:00", "Cambio de aceite", "Pablo Iriarte", "Honda Fit 2015", "Iván", "no-show"),
            (12, "16:00", "17:00", "Revisión de fugas", "Silvia Moreno", "Nissan March 2019", "Karla", "pending"),
            (13, "09:00", "11:00", "Servicio de 20.000 km", "Tomás Herrera", "Hyundai Accent 2021", "Iván", "confirmed"),
            (13, "14:00", "17:00", "Capacitación con proveedor", "", "", "", "confirmed"),
            (14, "08:00", "10:00", "Cambio de balatas", "Lucía Arriaga", "Suzuki Swift 2020", "Karla", "confirmed"),
            (14, "11:00", "12:00", "Escaneo computarizado", "Emilio Castro", "Chevrolet Onix 2023", "Iván", "confirmed"),
            (14, "13:00", "16:00", "Reparación de radiador", "Norma Peláez", "Ford Escape 2014", "Rubén", "pending"),
            (15, "09:00", "10:00", "Cambio de aceite", "Gerardo Ruiz", "Nissan Frontier 2018", "Iván", "confirmed"),
            (15, "10:00", "12:00", "Revisión general", "Paola Estrada", "Kia Sportage 2019", "Karla", "confirmed"),
        ]
        for day, start, end, activity, customer, vehicle, mechanic, status in records:
            starts_at = timezone.make_aware(datetime.strptime(f"2026-08-{day:02d} {start}", "%Y-%m-%d %H:%M"))
            ends_at = timezone.make_aware(datetime.strptime(f"2026-08-{day:02d} {end}", "%Y-%m-%d %H:%M"))
            blocked = not customer
            reservation = Reservation.objects.create(
                user=user, activity=activity, customer=customer, vehicle=vehicle, mechanic=mechanic,
                starts_at=starts_at, ends_at=ends_at, guests=0 if blocked else 1,
                status=status, is_blocked=blocked, idempotency_key=f"workshop-demo-{day}-{start.replace(':', '')}",
                notes="Bloqueo de horario" if blocked else "Reserva de ejemplo del taller",
            )
            ReservationEvent.objects.create(reservation=reservation, event_type="reservation.seeded", to_status=reservation.status)
        self.stdout.write(self.style.SUCCESS("Agenda demo del taller cargada: 15 reservas y 1 bloqueo."))
