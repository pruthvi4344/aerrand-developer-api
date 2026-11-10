"""The test payment page that checkout_url points to. No real money and no payment provider.

    GET  /v1/test-payments/<token>/   shows the booking and a Pay and a Cancel button
    POST /v1/test-payments/<token>/   with action=pay or action=cancel

The long random token in the link is what proves you may pay for this booking (like a real
checkout link), so the form doesn't need a login or a CSRF cookie.
"""

from django.http import Http404
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from . import lifecycle
from .models import Errand
from .shapes import money_text


def find_errands(token):
    errands = list(Errand.objects.filter(checkout_token=token).select_related("business").order_by("batch_index"))
    if not token or not errands:
        raise Http404("This payment link doesn't exist.")
    return errands


@csrf_exempt
def test_payment_page(request, token):
    errands = find_errands(token)
    first = errands[0]
    message = ""

    if request.method == "POST":
        action = request.POST.get("action")
        if first.payment_status or first.status == "cancelled":
            message = "Nothing changed: this booking is already paid or cancelled."
        elif action == "pay":
            lifecycle.mark_paid(errands, reference=f"test_payment:{token[:12]}")
            message = "Payment received (test). Aerrand is now looking for a driver."
        elif action == "cancel":
            for errand in errands:
                lifecycle.cancel(errand, "Payment cancelled on the test payment page", cancelled_by="customer")
            message = "Booking cancelled. Nothing was charged."
        errands = find_errands(token)  # show the new state
        first = errands[0]

    profile = getattr(first.business, "aerrand_user", None)
    return render(
        request,
        "public_api/test_payment.html",
        {
            "business": profile.business_name if profile else "Aerrand business",
            "errands": errands,
            "total": money_text(first.charge_total_cents),
            "paid": first.payment_status,
            "cancelled": first.status == "cancelled",
            "message": message,
        },
    )
