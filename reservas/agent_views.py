import json
from urllib.error import URLError
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.shortcuts import render
from django.core import signing
from django.core.exceptions import ValidationError
from . import agent
from .models import Reservation
from .views import reservation_payload


@login_required
def chat(request):
    return render(request, "reservas/chat.html")


@login_required
@require_POST
def propose(request):
    try:
        return JsonResponse(
            agent.propose(request.user, json.loads(request.body)["message"])
        )
    except (URLError, TimeoutError):
        return JsonResponse({"error": "Local language model unavailable."}, status=503)
    except (KeyError, TypeError, ValueError, ValidationError, Reservation.DoesNotExist):
        return JsonResponse(
            {"error": "Could not validate that request. Specify the booking details."},
            status=400,
        )


@login_required
@require_POST
def confirm(request):
    try:
        data = json.loads(request.body)
        if data.get("confirmed") is not True:
            return JsonResponse({"error": "Explicit confirmation required"}, status=400)
        return JsonResponse(
            reservation_payload(agent.confirm(request.user, data["confirmation_token"]))
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        ValidationError,
        signing.BadSignature,
        Reservation.DoesNotExist,
    ):
        return JsonResponse(
            {"error": "Proposal expired, changed or unavailable. Start again."},
            status=400,
        )
