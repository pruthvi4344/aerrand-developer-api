import uuid

from django.conf import settings
from django.db import models


class Quote(models.Model):
    """A price given by POST /v1/quotes. Stored in `api_quotes`. Valid for 15 minutes, usable once."""

    quote_id = models.CharField(max_length=40, unique=True)  # "qt_..."
    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_quotes")
    environment = models.CharField(max_length=4)  # "test" or "live", from the key that asked
    kind = models.CharField(max_length=10)  # "route" or "parcel"
    locations = models.JSONField(default=dict)  # the quoted pickup and stops, to compare at booking time
    response = models.JSONField(default=dict)  # exactly what we returned to the business
    route_price_cents = models.IntegerField()  # before tax
    hst_cents = models.IntegerField()
    charge_total_cents = models.IntegerField()  # what the business pays, tax in
    over_van_capacity = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "api_quotes"


class Errand(models.Model):
    """One delivery stop. A multi-stop route is several errands sharing a batch_id. Stored in `api_errands`."""

    errand_id = models.UUIDField(default=uuid.uuid4, unique=True)
    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_errands")
    test_mode = models.BooleanField(default=False)
    # The key that booked it, copied so the dashboard can still show it after the key is revoked.
    api_key_name = models.CharField(max_length=64, blank=True)
    api_key_prefix = models.CharField(max_length=24, blank=True)
    quote_id = models.CharField(max_length=40)
    reference = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, default="pending_payment")
    delivery_code = models.CharField(max_length=6)

    # Route (multi-stop) grouping. All None for a single drop-off.
    batch_id = models.UUIDField(null=True, blank=True)
    batch_index = models.IntegerField(null=True, blank=True)
    batch_size = models.IntegerField(null=True, blank=True)

    # Where from and where to: {"id", "label", "lat", "lng", "contact": {...}}
    pickup = models.JSONField(default=dict)
    dropoff = models.JSONField(default=dict)

    vehicle_type = models.CharField(max_length=20, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    parcel = models.JSONField(null=True, blank=True)  # single drop-off: {"size", "quantity", ...}
    parcels = models.JSONField(null=True, blank=True)  # multi-stop: {"small": 2, "medium": 1, ...}
    delivery_note = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    distance_km = models.CharField(max_length=20, blank=True)

    # Money, in cents. Route totals are the same on every stop; price_cents is this stop's share.
    route_price_cents = models.IntegerField()
    hst_cents = models.IntegerField()
    charge_total_cents = models.IntegerField()
    price_cents = models.IntegerField()
    payment_method = models.CharField(max_length=20, default="invoice")
    payment_email = models.CharField(max_length=255, blank=True)
    payment_status = models.BooleanField(default=False)

    checklists = models.JSONField(default=list, blank=True)  # [{"id", "title"}]
    tags = models.JSONField(default=list, blank=True)  # [{"id", "title"}]

    # Filled in by the driver system later. Always empty for now.
    driver = models.JSONField(null=True, blank=True)
    driver_location = models.JSONField(null=True, blank=True)  # {"lat", "lng", "heading", "updated_at"}
    proof_of_delivery = models.JSONField(null=True, blank=True)
    timeline = models.JSONField(default=list, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    cancellation = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "api_errands"


class IdempotencyRecord(models.Model):
    """Remembers the response to a request sent with an Idempotency-Key, for 24 hours."""

    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    environment = models.CharField(max_length=4)
    key = models.CharField(max_length=255)
    path = models.CharField(max_length=255)  # e.g. "POST /v1/errands"
    response_status = models.IntegerField()
    response_body = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "api_idempotency_keys"
        unique_together = [("business", "environment", "key", "path")]
