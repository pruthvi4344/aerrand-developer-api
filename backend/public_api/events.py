"""Webhook events (Aerrand API document, section 7e).

The webhook system belongs to a teammate. This file only builds the event; sending it is a TODO.
"""

import logging
import uuid

from django.utils import timezone

from .shapes import iso

logger = logging.getLogger(__name__)

EVENT_TYPES = [
    "errand.payment_confirmed",
    "errand.accepted",
    "errand.arrived_pickup",
    "errand.in_transit",
    "errand.arrived_dropoff",
    "errand.delivered",
    "errand.cancelled",
    "errand.dropoff_updated",
]


def emit_event(errand, event_type):
    """Build the webhook event for this errand and hand it to the webhook system."""
    now = timezone.now()
    driver = None
    if errand.driver:
        driver = {"name": errand.driver.get("name"), "vehicle_type": errand.driver.get("vehicle_type")}
    event = {
        "id": f"evt_{uuid.uuid4().hex[:10]}",
        "type": event_type,
        "created_at": iso(now),
        "data": {
            "errand_id": str(errand.errand_id),
            "batch_id": str(errand.batch_id) if errand.batch_id else None,
            "reference": errand.reference or None,
            "status": errand.status,
            "driver": driver,
            "occurred_at": iso(now),
        },
    }
    # TODO (webhooks teammate): there is no webhook module yet. Replace this line with a call to
    # its send function, e.g. send_webhook(errand.business, event). Sign it as described in 7e:
    #   Aerrand-Signature: t=<unix>,v1=<hex hmac_sha256 of "t.raw_body">
    logger.info("Webhook event not sent (no webhook system yet): %s %s", event_type, errand.errand_id)
    return event
