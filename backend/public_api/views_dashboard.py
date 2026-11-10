"""Dashboard view of the business's own errands (login token, not an API key)."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.tokens import TokenAuthentication

from .models import Errand
from .shapes import iso, money_number

MAX_ROWS = 200
FINISHED = ["delivered", "cancelled"]


def route_status(stops):
    """A route is finished only when every stop is. Otherwise it shows the first unfinished stop's status."""
    for stop in stops:
        if stop.status not in FINISHED:
            return stop.status
    return "delivered" if any(s.status == "delivered" for s in stops) else "cancelled"


def items_text(errand):
    """A short description of what is being delivered, e.g. "2 x medium" or "Shoes (small)"."""
    if errand.parcel:
        size, quantity = errand.parcel.get("size"), errand.parcel.get("quantity") or 1
        description = errand.parcel.get("description")
        if description:
            return f"{description} ({size})" if size else description
        return f"{quantity} x {size}" if size else None
    if errand.parcels:
        return ", ".join(f"{count} x {size}" for size, count in errand.parcels.items() if count)
    return None


def timeline(first, status):
    steps = [{"status": "pending_payment" if not first.test_mode else "pending", "at": iso(first.created_at)}]
    if not first.test_mode and first.payment_status:
        steps.append({"status": "pending", "at": iso(first.created_at)})
    for entry in first.timeline or []:
        if isinstance(entry, dict) and entry.get("status") and entry.get("at"):
            steps.append({"status": entry["status"], "at": entry["at"]})
    if status == "cancelled" and first.cancellation:
        steps.append({"status": "cancelled", "at": first.cancellation.get("cancelled_at")})
    return steps


def aerrand_row(stops):
    """One dashboard row: a single drop-off, or a whole route (stops sorted by batch_index)."""
    first = stops[0]
    status = route_status(stops)
    contact = first.dropoff.get("contact", {})
    return {
        "id": str(first.errand_id),
        "channel": "api",
        "externalReference": first.reference or None,
        "status": status,
        "pickup": first.pickup.get("label"),
        "dropoff": first.dropoff.get("label"),
        "stops": len(stops),
        "total": money_number(first.charge_total_cents),
        "createdAt": iso(first.created_at),
        "testMode": first.test_mode,
        "driver": (first.driver or {}).get("name"),
        "timeline": timeline(first, status),
        "customer": contact.get("name"),
        "items": items_text(first),
        "vehicle": first.vehicle_type or None,
        "keyName": first.api_key_name or None,
        "keyPrefix": first.api_key_prefix or None,
    }


class AerrandListView(APIView):
    """GET /v1/aerrands/?test=true  Newest first. Live only, unless test=true (then test and live)."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        errands = Errand.objects.filter(business=request.user)
        if request.query_params.get("test") != "true":
            errands = errands.filter(test_mode=False)

        rows, routes = [], {}
        for errand in errands.order_by("-created_at")[: MAX_ROWS * 5]:
            if errand.batch_id is None:
                rows.append([errand])
            elif errand.batch_id in routes:
                routes[errand.batch_id].append(errand)
            else:
                routes[errand.batch_id] = [errand]
                rows.append(routes[errand.batch_id])

        result = []
        for stops in rows[:MAX_ROWS]:
            stops.sort(key=lambda s: s.batch_index or 0)
            result.append(aerrand_row(stops))
        return Response(result)
