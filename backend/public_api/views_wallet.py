"""Wallet endpoints. Fake money: top-ups are paid on a test payment page, nothing real is charged.

    GET  /v1/wallet                                  (API key, wallet:read) balance + latest changes for the key's mode
    GET  /v1/dashboard/wallet/?test=true|false       (dashboard) both balances + transactions
    POST /v1/dashboard/wallet/top-up/                (dashboard) {"amount": 50, "environment": "test"} -> payment page link
    GET  /v1/dashboard/wallet/statement/?environment=live&period=week|month&start=2026-11-01   (dashboard) PDF
    GET/POST /v1/test-payments/top-up/<token>/       the fake payment page for a top-up
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response

from developer.views import DashboardView

from . import wallet
from .base import PublicView
from .models import TopUp, WalletTransaction
from .shapes import iso, money_text
from .statements import statement_filename, statement_pdf
from .views_dashboard import show_test


class WalletView(PublicView):
    endpoint = "GET /v1/wallet"

    def get(self, request):
        return Response(wallet.wallet_json(request.business, request.environment))


def dashboard_transaction(t):
    return {
        "id": t.transaction_id,
        "type": t.kind,  # topup, charge or refund
        "amount": t.amount_cents / 100,
        "balanceAfter": t.balance_after_cents / 100,
        "reference": t.reference or None,
        "description": t.description,
        "errandIds": t.errand_ids,
        "testMode": t.environment == "test",
        "at": iso(t.created_at),
    }


class DashboardWalletView(DashboardView):
    def get(self, request):
        transactions = WalletTransaction.objects.filter(business=request.user)
        if not show_test(request):
            transactions = transactions.filter(environment="live")
        return Response(
            {
                "currency": "CAD",
                "live": {"balance": wallet.balance_cents(request.user, "live") / 100},
                "test": {"balance": wallet.balance_cents(request.user, "test") / 100},
                "lowBalance": wallet.LOW_BALANCE_CENTS / 100,
                "minTopUp": wallet.MIN_TOP_UP_CENTS / 100,
                "maxTopUp": wallet.MAX_TOP_UP_CENTS / 100,
                "transactions": [dashboard_transaction(t) for t in transactions.order_by("-created_at")[:100]],
            }
        )


class DashboardTopUpView(DashboardView):
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        environment = body.get("environment")
        if environment not in ("test", "live"):
            return Response({"detail": "Choose the test or the live wallet."}, status=400)
        try:
            cents = int((Decimal(str(body.get("amount"))) * 100).to_integral_value())
        except (InvalidOperation, ValueError):
            cents = 0
        if not wallet.MIN_TOP_UP_CENTS <= cents <= wallet.MAX_TOP_UP_CENTS:
            return Response(
                {"detail": f"Top up between {wallet.dollars(wallet.MIN_TOP_UP_CENTS)} and {wallet.dollars(wallet.MAX_TOP_UP_CENTS)}."},
                status=400,
            )
        top_up = wallet.start_top_up(request.user, environment, cents)
        # A path, not a full URL: the dashboard opens it on its own site, which forwards /v1 to this server.
        return Response({"checkoutUrl": f"/v1/test-payments/top-up/{top_up.token}/"}, status=201)


@csrf_exempt
def top_up_page(request, token):
    """The fake payment page for a top-up. The long random token in the link is what allows paying."""
    top_up = TopUp.objects.filter(token=token).select_related("business").first()
    if not token or top_up is None:
        raise Http404("This top-up link doesn't exist.")
    message = ""
    if request.method == "POST":
        if top_up.status != "pending":
            message = "Nothing changed: this top-up is already paid or cancelled."
        elif request.POST.get("action") == "pay":
            wallet.finish_top_up(top_up)
            message = "Payment received (test). The money is in your wallet."
        elif request.POST.get("action") == "cancel":
            TopUp.objects.filter(pk=top_up.pk, status="pending").update(status="cancelled")
            message = "Top-up cancelled. Nothing was charged."
        top_up.refresh_from_db()

    profile = getattr(top_up.business, "aerrand_user", None)
    return render(
        request,
        "public_api/test_top_up.html",
        {
            "business": profile.business_name if profile else "Your business",
            "environment": top_up.environment,
            "amount": money_text(top_up.amount_cents),
            "balance": money_text(wallet.balance_cents(top_up.business, top_up.environment)),
            "status": top_up.status,
            "message": message,
        },
    )


def statement_response(business, request):
    """The PDF for ?environment=&period=&start=. Shared by the dashboard and the admin page."""
    params = request.query_params
    environment = params.get("environment", "live")
    period = params.get("period", "month")
    if environment not in ("test", "live") or period not in ("week", "month"):
        return Response({"detail": "Use environment=test|live and period=week|month."}, status=400)
    try:
        start = date.fromisoformat(params.get("start") or date.today().isoformat())
    except ValueError:
        return Response({"detail": "start must be a date like 2026-11-01."}, status=400)
    profile = getattr(business, "aerrand_user", None)
    name = profile.business_name if profile else business.email
    response = HttpResponse(statement_pdf(business, name, environment, period, start), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{statement_filename(name, environment, period, start)}"'
    return response


class DashboardStatementView(DashboardView):
    def get(self, request):
        return statement_response(request.user, request)
