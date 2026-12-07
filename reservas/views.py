from django.contrib.auth.decorators import login_required
from . import services
import json
import uuid
from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .forms import ReservationForm
from .models import Reservation, ReservationEvent


@login_required
def dashboard(request):
    user = request.user
    reservations = Reservation.objects.filter(user=user).order_by("starts_at")[:8]
    mechanics = Reservation.objects.filter(user=user).exclude(mechanic="").values_list("mechanic", flat=True).distinct()
    stats = {
        "upcoming": Reservation.objects.filter(user=user).exclude(status=Reservation.Status.CANCELLED).count(),
        "confirmed": Reservation.objects.filter(user=user, status=Reservation.Status.CONFIRMED).count(),
        "resources": mechanics.count(),
    }
    return render(request, "reservas/dashboard.html", {"reservations": reservations, "mechanics": mechanics, "stats": stats})


@login_required
def create_reservation(request):
    form = ReservationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            services.create(request.user, form.cleaned_data, request.POST.get('idempotency_key') or str(uuid.uuid4()))
            return redirect('dashboard')
        except (ValidationError, ValueError, KeyError) as exc:
            form.add_error(None, str(exc))
    return render(request, 'reservas/reservation_form.html', {'form': form})

@login_required
@require_http_methods(['POST'])
def cancel_reservation(request, reservation_id):
    get_object_or_404(Reservation, pk=reservation_id, user=request.user)
    try:
        services.cancel(request.user, reservation_id)
    except ValidationError as exc:
        messages.error(request, str(exc))
    return redirect('dashboard')


@login_required
def availability(request):
    date = request.GET.get("date") or timezone.localdate().isoformat()
    user = request.user
    mechanics = Reservation.objects.filter(user=user).exclude(mechanic="").values("mechanic").annotate(
        booking_count=Count("id", filter=Q(status__in=["pending", "confirmed"]))
    ).order_by("mechanic")
    return render(request, "reservas/availability.html", {"mechanics": mechanics, "selected_date": date})


@login_required
def calendar_view(request):
    today = timezone.localdate()
    demo_first = Reservation.objects.filter(user=request.user).order_by("starts_at").first()
    default_date = timezone.localtime(demo_first.starts_at).date() if demo_first else today
    try:
        selected_date = date.fromisoformat(request.GET.get("date", default_date.isoformat()))
    except (TypeError, ValueError):
        selected_date = today
    week_start = selected_date - timedelta(days=selected_date.weekday())
    week_end = week_start + timedelta(days=5)
    week_start_dt = timezone.make_aware(timezone.datetime.combine(week_start, timezone.datetime.min.time()))
    week_end_dt = timezone.make_aware(timezone.datetime.combine(week_end + timedelta(days=1), timezone.datetime.min.time()))
    mechanic = request.GET.get("mechanic")
    reservations = Reservation.objects.filter(
        user=request.user, starts_at__lt=week_end_dt, ends_at__gte=week_start_dt
    ).order_by("starts_at")
    if mechanic:
        reservations = reservations.filter(mechanic=mechanic)
    mechanics = Reservation.objects.filter(user=request.user).exclude(mechanic="").values_list("mechanic", flat=True).distinct().order_by("mechanic")
    days = []
    day_names = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"]
    for offset in range(6):
        current_day = week_start + timedelta(days=offset)
        days.append({
            "date": current_day,
            "name": day_names[offset],
            "is_today": current_day == today,
            "reservations": [r for r in reservations if timezone.localtime(r.starts_at).date() == current_day],
        })
    selected_id = request.GET.get("selected")
    selected_reservation = reservations.filter(pk=selected_id).first() if selected_id else reservations.first()
    previous_week = week_start - timedelta(days=7)
    next_week = week_start + timedelta(days=7)
    return render(request, "reservas/calendar.html", {
        "days": days,
        "reservations": reservations,
        "mechanics": mechanics,
        "selected_reservation": selected_reservation,
        "week_start": week_start,
        "week_end": week_end,
        "previous_week": previous_week,
        "next_week": next_week,
        "selected_mechanic": mechanic,
        "time_slots": range(8, 18),
    })


def reservation_payload(reservation):
    return {"id": reservation.id, "activity": reservation.activity, "customer": reservation.customer, "vehicle": reservation.vehicle, "mechanic": reservation.mechanic, "starts_at": reservation.starts_at.isoformat(), "ends_at": reservation.ends_at.isoformat(), "guests": reservation.guests, "status": reservation.status}


@login_required
@require_http_methods(['POST'])
def reservations_api(request):
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict): raise ValueError('Expected an object')
        reservation = services.create(request.user, data, request.headers.get('Idempotency-Key'))
        return JsonResponse(reservation_payload(reservation), status=201)
    except (KeyError, ValueError, TypeError, ValidationError) as exc:
        return JsonResponse({'error': str(exc)}, status=400)

@login_required
@require_http_methods(['PATCH', 'DELETE'])
def reservation_api(request, reservation_id):
    get_object_or_404(Reservation, pk=reservation_id, user=request.user)
    try:
        if request.method == 'DELETE':
            reservation = services.cancel(request.user, reservation_id)
        else:
            data = json.loads(request.body)
            if not isinstance(data, dict): raise ValueError('Expected an object')
            reservation = services.update(request.user, reservation_id, data)
        return JsonResponse(reservation_payload(reservation))
    except (KeyError, ValueError, TypeError, ValidationError) as exc:
        return JsonResponse({'error': str(exc)}, status=400)


@require_http_methods(["GET"])
@login_required
def reservation_status_api(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id, user=request.user)
    return JsonResponse({"id": reservation.id, "status": reservation.status, "label": reservation.get_status_display()})


@require_http_methods(["GET"])
@login_required
def availability_api(request):
    mechanics = Reservation.objects.filter(user=request.user).exclude(mechanic="").values_list("mechanic", flat=True).distinct()
    return JsonResponse({"mechanics": list(mechanics)})
