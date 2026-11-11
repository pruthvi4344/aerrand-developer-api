"""Business dashboard endpoints (signed in with the dashboard login, not an API key).

    GET  /v1/dashboard/errands/?test=true|false     this business's deliveries, newest first
    POST /v1/dashboard/errands/<id>/simulate/        start a pretend driver (test deliveries only)
    GET  /v1/dashboard/notifications/?test=...      the bell: unread count and latest messages
    POST /v1/dashboard/notifications/read/          mark them all read (the bell was opened)
"""

import uuid

from django.utils import timezone
from rest_framework import exceptions
from rest_framework.response import Response

from developer.views import DashboardView

from .errors import ApiError
from .models import Errand, Notification
from .shapes import iso
from .simulation import CAN_START_FROM, start_simulation

MAX_ROWS = 200


def show_test(request):
    """The dashboard's "Show test data" switch, sent as ?test=true or ?test=false."""
    return request.query_params.get("test", "true") == "true"


def items_text(errand):
    """What's in the delivery, e.g. "2 x Stoneware mug" or "2 small, 1 medium"."""
    if errand.parcel and errand.parcel.get("description"):
        return errand.parcel["description"]
    if errand.parcels:
        return ", ".join(f"{count} {size}" for size, count in errand.parcels.items())
    if errand.parcel:
        return f"{errand.parcel.get('quantity') or 1} {errand.parcel.get('size', '')}".strip()
    return None


def dashboard_row(errand):
    driver = None
    if errand.driver:
        driver = {
            "name": errand.driver.get("name"),
            "vehicleType": errand.driver.get("vehicle_type"),
            "vehicleModel": errand.driver.get("vehicle_model"),
            "plate": errand.driver.get("plate_number"),
            "rating": errand.driver.get("rating"),
        }
    return {
        "id": str(errand.errand_id),
        "channel": "api",
        "reference": errand.reference or None,
        "status": errand.status,
        "pickup": errand.pickup.get("label"),
        "dropoff": errand.dropoff.get("label"),
        "stops": errand.batch_size or 1,
        "items": items_text(errand),
        "vehicleType": errand.vehicle_type or None,
        "total": errand.charge_total_cents / 100,
        "price": errand.price_cents / 100,
        "paid": errand.payment_status,
        "paymentMethod": errand.payment_method,
        "keyPrefix": errand.api_key_prefix or None,
        "testMode": errand.test_mode,
        "driver": driver,
        "proofPhotoUrl": (errand.proof_of_delivery or {}).get("photo_url"),
        "timeline": [{"status": t.get("status"), "state": t.get("state"), "at": t.get("at")} for t in errand.timeline or []],
        "canSimulate": errand.test_mode and errand.payment_status and errand.status in CAN_START_FROM and not errand.simulating,
        "simulating": errand.simulating,
        "createdAt": iso(errand.created_at),
    }


class DashboardErrandsView(DashboardView):
    def get(self, request):
        errands = Errand.objects.filter(business=request.user)
        if not show_test(request):
            errands = errands.filter(test_mode=False)
        return Response([dashboard_row(e) for e in errands.order_by("-created_at")[:MAX_ROWS]])


class DashboardSimulateView(DashboardView):
    def post(self, request, errand_id):
        try:
            errand = Errand.objects.get(errand_id=uuid.UUID(str(errand_id)), business=request.user)
        except (Errand.DoesNotExist, ValueError):
            raise exceptions.NotFound("That delivery doesn't exist.")
        try:
            start_simulation(errand, request.build_absolute_uri("/v1/proof-photos/test-delivery.svg"))
        except ApiError as error:  # e.g. not paid yet, or already simulating
            return Response({"detail": error.message}, status=error.status)
        errand.refresh_from_db()
        return Response(dashboard_row(errand), status=202)


def own_notifications(request):
    notes = Notification.objects.filter(business=request.user)
    if not show_test(request):
        notes = notes.filter(test_mode=False)
    return notes


class NotificationsView(DashboardView):
    def get(self, request):
        notes = own_notifications(request)
        return Response(
            {
                "unread": notes.filter(read_at__isnull=True).count(),
                "items": [
                    {
                        "id": str(n.pk),
                        "kind": n.kind,
                        "title": n.title,
                        "body": n.body,
                        "errandId": n.errand_id,
                        "testMode": n.test_mode,
                        "read": n.read_at is not None,
                        "createdAt": iso(n.created_at),
                    }
                    for n in notes.order_by("-created_at")[:30]
                ],
            }
        )


class NotificationsReadView(DashboardView):
    def post(self, request):
        own_notifications(request).filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)
