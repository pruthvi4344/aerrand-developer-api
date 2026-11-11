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
    api_key_prefix = models.CharField(max_length=24, blank=True)  # which key booked it, e.g. aer_test_7Kc2Qm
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
    payment_reference = models.CharField(max_length=80, blank=True)  # e.g. "test_payment:..." once paid
    # Secret part of the test payment page link (checkout_link payments). Shared by all stops of a route.
    checkout_token = models.CharField(max_length=64, blank=True, db_index=True)
    simulating = models.BooleanField(default=False)  # a pretend driver is running (test errands only)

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


class Notification(models.Model):
    """A message for the business dashboard's bell, e.g. "Driver Sam O. assigned". Stored in `notifications`."""

    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30)  # booked, driver_assigned, delivered, cancelled
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300, blank=True)
    errand_id = models.CharField(max_length=40, blank=True)
    test_mode = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]


class WebhookEndpoint(models.Model):
    """A URL a business wants events sent to. Stored in `webhook_endpoints`."""

    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="webhook_endpoints")
    url = models.CharField(max_length=2048)
    description = models.CharField(max_length=255, blank=True)
    events = models.JSONField(default=list)  # event types, or ["*"] for all
    enabled = models.BooleanField(default=True)
    secret_encrypted = models.TextField()  # signing secret, encrypted (we need it again to sign)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "webhook_endpoints"


class WebhookAttempt(models.Model):
    """One try at sending one event to one endpoint. Stored in `webhook_attempts`."""

    endpoint = models.ForeignKey(WebhookEndpoint, on_delete=models.CASCADE, related_name="attempts")
    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="webhook_attempts")
    event_id = models.CharField(max_length=40)
    event_type = models.CharField(max_length=60)
    payload = models.JSONField()  # the event exactly as sent
    test_mode = models.BooleanField(default=False)
    attempt = models.IntegerField(default=1)  # 1 = first try, 2 = first retry, ...
    status_code = models.IntegerField(null=True, blank=True)  # None = no answer (timeout, connection error)
    latency_ms = models.IntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    succeeded = models.BooleanField(default=False)
    next_retry_at = models.DateTimeField(null=True, blank=True)  # set when this failed and a retry is due
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "webhook_attempts"
        ordering = ["-created_at"]


class ShowcaseRun(models.Model):
    """The current showcase run (/showcase): the demo key and webhook secret, kept encrypted. Stored in `showcase_runs`."""

    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="showcase_runs")
    key_encrypted = models.TextField(blank=True)
    webhook_secret_encrypted = models.TextField(blank=True)
    errand_id = models.CharField(max_length=40, blank=True)
    checkout_url = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "showcase_runs"


class WebhookReceipt(models.Model):
    """A webhook the showcase's built-in test receiver got. Stored in `showcase_webhook_receipts`."""

    business = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="showcase_receipts")
    event_id = models.CharField(max_length=40)
    event_type = models.CharField(max_length=60)
    errand_id = models.CharField(max_length=40, blank=True)
    headers = models.JSONField(default=dict)
    body = models.JSONField(default=dict)
    signature_valid = models.BooleanField(default=False)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "showcase_webhook_receipts"
        ordering = ["-received_at"]
