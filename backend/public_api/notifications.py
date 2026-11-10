"""Messages for the business dashboard's bell (Notification model)."""

from .models import Notification

# Webhook events that also tell the business something worth a pop-up.
EVENT_TO_KIND = {
    "errand.accepted": "driver_assigned",
    "errand.delivered": "delivered",
    "errand.cancelled": "cancelled",
}


def where(errand):
    return errand.reference or errand.dropoff.get("label") or "A delivery"


def message(errand, kind, stop_count=1):
    """(title, body) for a notification."""
    if kind == "booked":
        stops = f" ({stop_count} stops)" if stop_count > 1 else ""
        return "New delivery booked", f"{where(errand)}{stops} to {errand.dropoff.get('label')}"
    if kind == "driver_assigned":
        driver = errand.driver or {}
        return (
            f"Driver {driver.get('name', '')} assigned ({driver.get('vehicle_type', '')}, {driver.get('plate_number', '')})",
            where(errand),
        )
    if kind == "delivered":
        return "Delivered", f"{where(errand)} was delivered to {errand.dropoff.get('label')}"
    return "Cancelled", f"{where(errand)} was cancelled"


def notify(errand, kind, stop_count=1):
    title, body = message(errand, kind, stop_count)
    Notification.objects.create(
        business=errand.business,
        kind=kind,
        title=title[:120],
        body=body[:300],
        errand_id=str(errand.errand_id),
        test_mode=errand.test_mode,
    )


def notify_for_event(errand, event_type):
    if event_type in EVENT_TO_KIND:
        notify(errand, EVENT_TO_KIND[event_type])
