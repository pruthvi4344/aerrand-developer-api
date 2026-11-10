"""Admin endpoints for deliveries and payments (Aerrand admin page, /admin in the frontend).

Every view needs an admin token from aerrand_admins (AdminView).
"""

import uuid
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.response import Response

from accounts.admin_api import AdminView
from accounts.models import AerrandUser, BusinessVerification
from developer.models import ApiKey, ApiRequestLog

from . import lifecycle
from .models import Errand, WebhookAttempt
from .shapes import iso, money_text
from .webhooks import RETRY_DELAYS


def business_name(errand):
    profile = getattr(errand.business, "aerrand_user", None)
    return profile.business_name if profile else errand.business.email


def payment_row(errand, stops):
    return {
        "errand_id": str(errand.errand_id),
        "business": business_name(errand),
        "reference": errand.reference or None,
        "dropoff": errand.dropoff.get("label"),
        "stops": stops,
        "total": money_text(errand.charge_total_cents),
        "method": errand.payment_method,
        "test_mode": errand.test_mode,
        "created_at": iso(errand.created_at),
    }


class UnpaidInvoicesView(AdminView):
    """GET /v1/admin/payments/: bookings paid by invoice that aren't paid yet. One row per payment."""

    def get(self, request):
        unpaid = Errand.objects.filter(payment_method="invoice", payment_status=False, status="pending_payment")
        rows = []
        seen_batches = set()
        for errand in unpaid.select_related("business").order_by("-created_at"):
            if errand.batch_id:
                if errand.batch_id in seen_batches:
                    continue  # one row for a whole route
                seen_batches.add(errand.batch_id)
            rows.append(payment_row(errand, errand.batch_size or 1))
        return Response(rows)


class MarkPaidView(AdminView):
    """POST /v1/admin/payments/<errand_id>/mark-paid/: the invoice was paid, so release the booking."""

    def post(self, request, errand_id):
        try:
            errand = Errand.objects.get(errand_id=uuid.UUID(str(errand_id)))
        except (Errand.DoesNotExist, ValueError):
            raise exceptions.NotFound("That booking no longer exists.")
        if errand.payment_status or errand.status != "pending_payment":
            return Response({"detail": "This booking is already paid or cancelled."}, status=409)

        lifecycle.mark_paid(lifecycle.errands_paid_together(errand), reference=f"invoice_paid:{request.user.username}")
        return Response(payment_row(errand, errand.batch_size or 1))


# ---------------------------------------------------------------------------
# Businesses and overview
# ---------------------------------------------------------------------------

LOCAL_TIME = ZoneInfo("America/Toronto")  # "today" means today in Windsor


def start_of_today():
    now = timezone.now().astimezone(LOCAL_TIME)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def business_row(profile):
    user = profile.user
    keys = ApiKey.objects.filter(owner=user)
    last_used = keys.exclude(last_used_at=None).order_by("-last_used_at").values_list("last_used_at", flat=True).first()
    return {
        "id": str(user.pk),
        "name": profile.full_name,
        "business": profile.business_name,
        "email": profile.email,
        "status": profile.approval_status,  # pending, approved, rejected or suspended
        "activeKeys": keys.filter(status="active").count(),
        "deliveries": Errand.objects.filter(business=user).count(),
        "lastApiUse": iso(last_used),
        "joinedAt": iso(profile.created_at),
    }


class BusinessListView(AdminView):
    """GET /v1/admin/businesses/: every business, newest first."""

    def get(self, request):
        profiles = AerrandUser.objects.select_related("user").order_by("-created_at")
        return Response([business_row(p) for p in profiles])


class BusinessSuspendView(AdminView):
    """POST /v1/admin/businesses/<id>/suspend/ or /unsuspend/.

    A suspended business gets 412 business_not_approved on every API call until it's unsuspended.
    """

    def post(self, request, user_id, action):
        try:
            profile = AerrandUser.objects.filter(user_id=user_id).select_related("user").first()
        except (DjangoValidationError, ValueError, TypeError):  # not a valid id
            profile = None
        if profile is None:
            raise exceptions.NotFound("That business no longer exists.")
        if action == "suspend":
            if profile.approval_status != "approved":
                return Response({"detail": "Only approved businesses can be suspended."}, status=409)
            profile.approval_status = "suspended"
        elif action == "unsuspend":
            if profile.approval_status != "suspended":
                return Response({"detail": "This business isn't suspended."}, status=409)
            profile.approval_status = "approved"
        else:
            raise exceptions.NotFound()
        profile.save()
        return Response(business_row(profile))


class AdminOverviewView(AdminView):
    """GET /v1/admin/overview/: today's numbers for the admin Overview page."""

    def get(self, request):
        today = start_of_today()
        deliveries = Errand.objects.filter(created_at__gte=today)
        failed = WebhookAttempt.objects.filter(created_at__gte=today, succeeded=False)
        return Response(
            {
                "pendingApprovals": BusinessVerification.objects.filter(status="pending").count(),
                "deliveriesToday": deliveries.count(),
                "liveDeliveriesToday": deliveries.filter(test_mode=False).count(),
                "apiCallsToday": ApiRequestLog.objects.filter(created_at__gte=today).count(),
                "apiErrorsToday": ApiRequestLog.objects.filter(created_at__gte=today, status_code__gte=400).count(),
                "failedWebhooksToday": failed.count(),
                # Failed and out of retries: someone should look at these endpoints.
                "webhooksGivenUp": failed.filter(next_retry_at=None, attempt__gt=len(RETRY_DELAYS)).count(),
                "suspendedBusinesses": AerrandUser.objects.filter(approval_status="suspended").count(),
            }
        )
