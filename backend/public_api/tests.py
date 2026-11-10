from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import AerrandUser
from developer.models import SCOPES
from developer.views import create_api_key

from .models import Errand, Quote, WebhookAttempt

User = get_user_model()

PICKUP = {"lat": "42.3149", "lng": "-83.0364"}  # inside Windsor
DROPOFF = {"lat": "42.3201", "lng": "-83.0187"}  # inside Windsor
TORONTO = {"lat": "43.6532", "lng": "-79.3832"}  # outside every service area


def make_business(email, approval="approved"):
    user = User.objects.create_user(username=email, email=email, password="pass-12345")
    AerrandUser.objects.create(user=user, full_name="Test", email=email, business_name="Acme", approval_status=approval)
    return user


def make_key(user, environment="test", scopes=None, name="Server"):
    _, full_key = create_api_key(user, name, environment, scopes or list(SCOPES), None)
    return full_key


def booking(quote_id, dropoff=DROPOFF, pickup=PICKUP, **extra):
    return {
        "quote_id": quote_id,
        "reference": "SHOP-1",
        "pickup": {"label": "500 Ouellette Ave", **pickup,
                   "contact": {"name": "Store 14", "phone_number": "+15195550137", "preference": "pickup"}},
        "dropoff": {"label": "1823 Wyandotte St E", **dropoff,
                    "contact": {"name": "Jordan", "phone_number": "+15195550188", "preference": "leave_at_door"}},
        **extra,
    }


class PublicApiTestCase(APITestCase):
    def setUp(self):
        self.business = make_business("acme@test.dev")
        self.key = make_key(self.business)
        self.use(self.key)

    def use(self, key):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {key}")

    def quote(self, dropoff=DROPOFF, pickup=PICKUP):
        body = {"pickup": pickup, "stops": [{**dropoff, "parcels": {"small": 2}}]}
        response = self.client.post("/v1/quotes", body, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data["quote_id"]

    def create_errand(self, **headers):
        response = self.client.post("/v1/errands", booking(self.quote()), format="json", **headers)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data


class KeyCheckTests(PublicApiTestCase):
    def test_no_key_is_401(self):
        self.client.credentials()
        response = self.client.get("/v1/service-areas")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"]["code"], "invalid_api_key")

    def test_revoked_key_is_401(self):
        self.client.credentials()
        key = make_key(self.business, name="Old")
        self.use(key)
        from developer.models import ApiKey
        ApiKey.objects.filter(name="Old").update(status="revoked")
        self.assertEqual(self.client.get("/v1/service-areas").status_code, 401)

    def test_missing_permission_is_403_and_names_it(self):
        self.use(make_key(self.business, scopes=["quotes:read"], name="Quotes only"))
        response = self.client.post("/v1/errands", booking("qt_x"), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "insufficient_scope")
        self.assertIn("Create and update aerrands", response.data["error"]["message"])

    def test_business_not_approved_is_412(self):
        pending = make_business("pending@test.dev", approval="pending")
        self.use(make_key(pending))
        response = self.client.get("/v1/service-areas")
        self.assertEqual(response.status_code, 412)
        self.assertEqual(response.data["error"]["code"], "business_not_approved")

    def test_service_areas(self):
        areas = self.client.get("/v1/service-areas").data["serviceAreas"]
        self.assertEqual(areas[0]["slug"], "windsor")


class DataRuleTests(PublicApiTestCase):
    def test_other_business_errand_is_404(self):
        errand_id = self.create_errand()["errand_id"]
        self.use(make_key(make_business("other@test.dev")))
        response = self.client.get(f"/v1/errands/{errand_id}")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "errand_not_found")

    def test_test_key_cannot_see_live_errand(self):
        self.use(make_key(self.business, environment="live", name="Live"))
        live = self.create_errand()
        self.assertEqual(live["status"], "pending_payment")
        self.use(self.key)  # test key, same business
        self.assertEqual(self.client.get(f"/v1/errands/{live['errand_id']}").status_code, 404)

    def test_expired_quote_is_409(self):
        quote_id = self.quote()
        Quote.objects.filter(quote_id=quote_id).update(expires_at=timezone.now() - timedelta(minutes=1))
        response = self.client.post("/v1/errands", booking(quote_id), format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "quote_expired")

    def test_quote_can_only_be_used_once(self):
        quote_id = self.quote()
        self.assertEqual(self.client.post("/v1/errands", booking(quote_id), format="json").status_code, 201)
        self.assertEqual(self.client.post("/v1/errands", booking(quote_id), format="json").status_code, 400)

    def test_same_idempotency_key_creates_one_errand(self):
        body = booking(self.quote())
        first = self.client.post("/v1/errands", body, format="json", HTTP_IDEMPOTENCY_KEY="abc-123")
        second = self.client.post("/v1/errands", body, format="json", HTTP_IDEMPOTENCY_KEY="abc-123")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(first.data["errand_id"], second.data["errand_id"])
        self.assertEqual(second["Idempotent-Replayed"], "true")
        self.assertEqual(Errand.objects.count(), 1)

    def test_public_endpoint_hides_private_fields(self):
        errand_id = self.create_errand()["errand_id"]
        self.client.credentials()  # no key needed
        response = self.client.get(f"/v1/errands/{errand_id}/public")
        self.assertEqual(response.status_code, 200)
        text = str(response.data)
        errand = Errand.objects.get(errand_id=errand_id)
        self.assertNotIn("delivery_code", text)
        self.assertNotIn(errand.delivery_code, text)
        self.assertNotIn("+1519", text)  # no phone numbers
        self.assertNotIn("price", text)

    def test_address_outside_service_area_is_412(self):
        quote_id = self.quote(dropoff=TORONTO)
        response = self.client.post("/v1/errands", booking(quote_id, dropoff=TORONTO), format="json")
        self.assertEqual(response.status_code, 412)
        self.assertEqual(response.data["error"]["code"], "service_area_unavailable")
        self.assertFalse(response.data["error"]["details"]["dropoffs"][0]["inside"])
        self.assertEqual(response.data["error"]["details"]["nearestCity"]["slug"], "windsor")

    def test_bad_input_is_validation_failed(self):
        bad = booking(self.quote(), dropoff={"lat": "0", "lng": "0"})
        bad["pickup"]["lat"] = 42.3149  # a number, not a string
        response = self.client.post("/v1/errands", bad, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_failed")
        self.assertIn("pickup.lat", response.data["error"]["details"])
        self.assertIn("dropoff.lat", response.data["error"]["details"])


class HappyPathTests(PublicApiTestCase):
    def test_quote_create_track_update_cancel(self):
        created = self.create_errand(HTTP_IDEMPOTENCY_KEY="order-1")
        errand_id = created["errand_id"]
        self.assertEqual(created["status"], "pending")  # test key: paid straight away
        self.assertEqual(created["payment"]["status"], "paid")
        self.assertEqual(len(created["delivery_code"]), 6)

        tracking = self.client.get(f"/v1/errands/{errand_id}/tracking")
        self.assertEqual(tracking.status_code, 200)
        self.assertTrue(tracking.data["status"])
        self.assertIsNone(tracking.data["data"]["driver"])

        update = self.client.put(f"/v1/errands/{errand_id}/dropoff", {"instructions": "Buzzer 4B"}, format="json")
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.data["data"]["instructions"], "Buzzer 4B")
        self.assertEqual(update.data["data"]["name"], "Jordan")  # untouched fields stay

        cancel = self.client.post(f"/v1/errands/{errand_id}/cancel", {"reason": "Customer changed mind"}, format="json")
        self.assertEqual(cancel.status_code, 200)
        self.assertEqual(cancel.data["status"], "cancelled")
        again = self.client.post(f"/v1/errands/{errand_id}/cancel", format="json")
        self.assertEqual(again.data["error"]["code"], "cancel_not_allowed")
        closed = self.client.put(f"/v1/errands/{errand_id}/dropoff", {"instructions": "x"}, format="json")
        self.assertEqual(closed.data["error"]["code"], "edit_window_closed")

    def test_multi_stop_route_shares_batch_and_splits_price(self):
        second = {"lat": "42.2789", "lng": "-82.9912"}
        quote = self.client.post("/v1/quotes", {"pickup": PICKUP, "stops": [
            {**DROPOFF, "parcels": {"small": 2, "medium": 1}}, {**second, "parcels": {"small": 4}}]}, format="json").data
        self.assertEqual(quote["stopCount"], 2)
        stop = booking("x")["dropoff"]
        body = {"quote_id": quote["quote_id"], "pickup": booking("x")["pickup"], "dropoffs": [
            {**stop, "reference": "A"}, {**stop, **second, "reference": "B"}]}
        response = self.client.post("/v1/errands", body, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["stop_count"], 2)
        prices = [round(float(s["price"]) * 100) for s in response.data["stops"]]
        self.assertEqual(sum(prices), quote["amount_cents"])
        self.assertEqual(Errand.objects.filter(batch_id=response.data["batch_id"]).count(), 2)

    def test_checklists_and_tags(self):
        errand_id = self.create_errand()["errand_id"]
        generated = self.client.post("/v1/checklists/generate", {"description": "65 inch TV"}, format="json")
        self.assertEqual(generated.data, {"checklist": [], "suggested_size": None, "suggested_tags": []})

        for _ in range(2):  # calling twice is safe
            tags = self.client.post(f"/v1/errands/{errand_id}/tags", {"tags": ["Fragile", "Fragile", "Electronics"]}, format="json")
        self.assertEqual([t["title"] for t in tags.data["data"]], ["Fragile", "Electronics"])
        self.assertEqual(len(Errand.objects.get(errand_id=errand_id).tags), 2)
        bad = self.client.post(f"/v1/errands/{errand_id}/tags", {"tags": ["Pizza"]}, format="json")
        self.assertEqual(bad.status_code, 400)


class ApiLogTests(PublicApiTestCase):
    def dashboard(self, user):
        from accounts.tokens import make_token

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user)}")
        return self.client.get("/v1/api-logs/")

    def test_requests_are_logged_without_the_key(self):
        from developer.models import ApiRequestLog

        response = self.client.get("/v1/service-areas")
        self.assertTrue(response["X-Request-Id"].startswith("req_"))
        self.use(make_key(self.business, scopes=["quotes:read"], name="Quotes only"))
        self.client.post("/v1/errands", booking("qt_x"), format="json")  # 403

        logs = self.dashboard(self.business).data
        self.assertEqual([log["status"] for log in logs], [403, 200])  # newest first
        self.assertEqual(logs[0]["errorCode"], "insufficient_scope")
        self.assertEqual(logs[0]["path"], "/v1/errands")
        self.assertEqual(logs[1]["id"], response["X-Request-Id"])
        self.assertTrue(all(len(log["keyPrefix"]) == len("aer_test_") + 6 for log in logs))
        stored = str(list(ApiRequestLog.objects.values()))
        self.assertNotIn(self.key, stored)  # the full key is never saved

    def test_each_business_sees_only_its_own_logs(self):
        self.client.get("/v1/service-areas")
        other = make_business("other@test.dev")
        self.assertEqual(self.dashboard(other).data, [])

    def test_unknown_key_is_not_logged(self):
        from developer.models import ApiRequestLog

        self.use("aer_test_" + "x" * 40)
        self.assertEqual(self.client.get("/v1/service-areas").status_code, 401)
        self.assertEqual(ApiRequestLog.objects.count(), 0)


class VehicleTests(PublicApiTestCase):
    def quote_for(self, parcels, **extra):
        body = {"pickup": PICKUP, "stops": [{**DROPOFF, "parcels": parcels}], **extra}
        return self.client.post("/v1/quotes", body, format="json")

    def test_recommended_vehicle_is_the_smallest_that_fits(self):
        # small = 0.5 units, medium = 1, large = 2 (vehicles.py)
        self.assertEqual(self.quote_for({"small": 2}).data["recommendedVehicle"], "scooter")  # 1 unit
        self.assertEqual(self.quote_for({"medium": 6}).data["recommendedVehicle"], "car")  # 6 units
        quote = self.quote_for({"large": 5}).data  # 10 units
        self.assertEqual(quote["recommendedVehicle"], "van")
        fits = {option["vehicle"]: option["fits"] for option in quote["vehicleOptions"]}
        self.assertEqual(fits, {"scooter": False, "car": False, "van": True, "truck": True})

    def test_too_small_vehicle_is_rejected(self):
        quote_id = self.quote_for({"large": 5}).data["quote_id"]
        response = self.client.post("/v1/errands", booking(quote_id, vehicle_type="scooter"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_failed")
        self.assertEqual(response.data["error"]["details"]["vehicle_type"], ["These parcels need a van or bigger."])
        self.assertEqual(Errand.objects.count(), 0)

        too_small_quote = self.quote_for({"large": 5}, vehicle_type="car")
        self.assertEqual(too_small_quote.status_code, 400)

    def test_bigger_vehicle_than_needed_is_allowed(self):
        quote_id = self.quote_for({"small": 2}).data["quote_id"]
        response = self.client.post("/v1/errands", booking(quote_id, vehicle_type="truck"), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["vehicle_type"], "truck")

    def test_booking_without_a_vehicle_uses_the_recommended_one(self):
        quote = self.quote_for({"medium": 6}).data
        response = self.client.post("/v1/errands", booking(quote["quote_id"]), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["vehicle_type"], "car")
        self.assertEqual(Errand.objects.get(errand_id=response.data["errand_id"]).vehicle_type, quote["recommendedVehicle"])

    def test_load_bigger_than_every_vehicle_cannot_be_booked(self):
        quote_id = self.quote_for({"large": 21}).data["quote_id"]  # 42 units, the truck carries 40
        response = self.client.post("/v1/errands", booking(quote_id), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "route_over_capacity")


@override_settings(API_RATE_LIMIT_PER_MINUTE=3)
class RateLimitTests(PublicApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    # Freeze the clock 40 seconds into a minute, so all requests land in the same minute.
    @patch("developer.rate_limit.time.time", return_value=1_800_000_040.0)
    def test_too_many_requests_returns_429(self, _clock):
        for _ in range(3):
            self.assertEqual(self.client.get("/v1/service-areas").status_code, 200)
        response = self.client.get("/v1/service-areas")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["error"]["code"], "rate_limited")
        self.assertEqual(response.data["error"]["message"], "Too many requests. Try again in 20 seconds.")
        self.assertEqual(response["Retry-After"], "20")

    @patch("developer.rate_limit.time.time", return_value=1_800_000_040.0)
    def test_each_key_has_its_own_limit(self, _clock):
        for _ in range(4):
            self.client.get("/v1/service-areas")
        self.use(make_key(self.business, name="Second key"))
        self.assertEqual(self.client.get("/v1/service-areas").status_code, 200)

    def test_next_minute_starts_a_new_count(self):
        with patch("developer.rate_limit.time.time", return_value=1_800_000_040.0):
            for _ in range(4):
                self.client.get("/v1/service-areas")
        with patch("developer.rate_limit.time.time", return_value=1_800_000_061.0):
            self.assertEqual(self.client.get("/v1/service-areas").status_code, 200)


class PaymentTests(PublicApiTestCase):
    def book(self, method, environment="live"):
        self.use(make_key(self.business, environment=environment, name=f"{environment} {method}"))
        response = self.client.post("/v1/errands", booking(self.quote(), payment={"method": method}), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_checkout_link_pay(self):
        booked = self.book("checkout_link")
        self.assertEqual(booked["status"], "pending_payment")
        url = booked["payment"]["checkout_url"]
        self.assertIn("/v1/test-payments/", url)

        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "TEST PAYMENT")

        self.client.post(url, {"action": "pay"})
        errand = Errand.objects.get(errand_id=booked["errand_id"])
        self.assertTrue(errand.payment_status)
        self.assertEqual(errand.status, "broadcasted")
        self.assertEqual([t["status"] for t in errand.timeline], ["pending_payment", "pending", "broadcasted"])

        after = self.client.get(f"/v1/errands/{booked['errand_id']}").data
        self.assertEqual(after["payment"]["status"], "paid")
        self.assertIsNone(after["payment"]["checkout_url"])

    def test_checkout_link_cancel(self):
        booked = self.book("checkout_link")
        self.client.post(booked["payment"]["checkout_url"], {"action": "cancel"})
        errand = Errand.objects.get(errand_id=booked["errand_id"])
        self.assertEqual(errand.status, "cancelled")
        self.assertFalse(errand.payment_status)

    def test_test_key_with_checkout_link_also_gets_the_payment_page(self):
        booked = self.book("checkout_link", environment="test")
        self.assertEqual(booked["status"], "pending_payment")
        self.assertIsNotNone(booked["payment"]["checkout_url"])

    def test_admin_marks_invoice_paid(self):
        from accounts.admin_api import make_admin_token
        from accounts.models import AerrandAdmin

        booked = self.book("invoice")
        self.assertIsNone(booked["payment"]["checkout_url"])
        admin = AerrandAdmin.objects.create(username="ops", password="admin-pass-123", full_name="Ops")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_admin_token(admin)}")

        unpaid = self.client.get("/v1/admin/payments/").data
        self.assertEqual([row["errand_id"] for row in unpaid], [booked["errand_id"]])
        self.assertEqual(self.client.post(f"/v1/admin/payments/{booked['errand_id']}/mark-paid/").status_code, 200)

        errand = Errand.objects.get(errand_id=booked["errand_id"])
        self.assertEqual(errand.status, "broadcasted")
        self.assertEqual(self.client.get("/v1/admin/payments/").data, [])


class SimulationTests(PublicApiTestCase):
    @patch("public_api.lifecycle.emit_event")
    def test_test_errand_is_driven_to_delivered(self, emit):
        quote_id = self.client.post("/v1/quotes", {"pickup": PICKUP, "stops": [{**DROPOFF, "parcels": {"medium": 6}}]}, format="json").data["quote_id"]
        errand_id = self.client.post("/v1/errands", booking(quote_id), format="json").data["errand_id"]

        response = self.client.post(f"/v1/errands/{errand_id}/simulate")
        self.assertEqual(response.status_code, 202)

        errand = Errand.objects.get(errand_id=errand_id)  # steps ran right away (tests run background work inline)
        self.assertEqual(errand.status, "delivered")
        self.assertEqual(
            [t["status"] for t in errand.timeline][-6:],
            ["accepted", "arrived", "picked_up", "in_transit", "arrived_dropoff", "delivered"],
        )
        self.assertEqual(errand.driver["vehicle_type"], "car")  # matches the booked vehicle
        self.assertTrue(errand.driver["plate_number"])
        self.assertEqual(errand.driver_location["lat"], float(DROPOFF["lat"]))
        self.assertIn("/v1/proof-photos/test-delivery.svg", errand.proof_of_delivery["photo_url"])
        self.assertFalse(errand.simulating)
        events = [call.args[1] for call in emit.call_args_list]
        self.assertEqual(
            events,
            ["errand.accepted", "errand.arrived_pickup", "errand.in_transit", "errand.arrived_dropoff", "errand.delivered"],
        )

    def test_live_key_cannot_simulate(self):
        self.use(make_key(self.business, environment="live", name="Live"))
        response = self.client.post(f"/v1/errands/{self.create_errand()['errand_id']}/simulate")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "test_key_required")

    def test_unpaid_errand_cannot_be_simulated(self):
        quote_id = self.quote()
        booked = self.client.post("/v1/errands", booking(quote_id, payment={"method": "checkout_link"}), format="json").data
        response = self.client.post(f"/v1/errands/{booked['errand_id']}/simulate")
        self.assertEqual(response.status_code, 409)

    def test_proof_photo_placeholder(self):
        response = self.client.get("/v1/proof-photos/test-delivery.svg")
        self.assertEqual(response["Content-Type"], "image/svg+xml")


class DashboardDeliveryTests(PublicApiTestCase):
    def as_dashboard(self, user):
        from accounts.tokens import make_token

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user)}")

    def test_deliveries_list_and_test_toggle(self):
        errand_id = self.client.post(
            "/v1/errands", booking(self.quote(), parcel={"size": "small", "quantity": 2, "description": "2 x Stoneware mug"}), format="json"
        ).data["errand_id"]
        self.as_dashboard(self.business)

        rows = self.client.get("/v1/dashboard/errands/?test=true").data
        self.assertEqual(rows[0]["id"], errand_id)
        self.assertEqual(rows[0]["items"], "2 x Stoneware mug")
        self.assertTrue(rows[0]["keyPrefix"].startswith("aer_test_"))
        self.assertTrue(rows[0]["canSimulate"])
        self.assertEqual(self.client.get("/v1/dashboard/errands/?test=false").data, [])  # test data hidden

        self.as_dashboard(make_business("other@test.dev"))
        self.assertEqual(self.client.get("/v1/dashboard/errands/").data, [])

    def test_notifications_from_booking_to_delivery(self):
        errand_id = self.create_errand()["errand_id"]
        self.as_dashboard(self.business)

        bell = self.client.get("/v1/dashboard/notifications/").data
        self.assertEqual(bell["unread"], 1)
        self.assertEqual(bell["items"][0]["title"], "New delivery booked")

        simulated = self.client.post(f"/v1/dashboard/errands/{errand_id}/simulate/")
        self.assertEqual(simulated.status_code, 202)
        titles = [n["title"] for n in self.client.get("/v1/dashboard/notifications/").data["items"]]
        self.assertEqual(titles[0], "Delivered")
        self.assertTrue(titles[1].startswith("Driver ") and "assigned (" in titles[1])

        self.client.post("/v1/dashboard/notifications/read/")
        self.assertEqual(self.client.get("/v1/dashboard/notifications/").data["unread"], 0)
        self.assertEqual(self.client.get("/v1/dashboard/notifications/?test=false").data["items"], [])

    def test_simulate_twice_is_refused_after_delivery(self):
        errand_id = self.create_errand()["errand_id"]
        self.as_dashboard(self.business)
        self.client.post(f"/v1/dashboard/errands/{errand_id}/simulate/")
        again = self.client.post(f"/v1/dashboard/errands/{errand_id}/simulate/")
        self.assertEqual(again.status_code, 409)
        self.assertIn("delivered", again.data["detail"])


def fake_response(status_code):
    response = type("FakeResponse", (), {})()
    response.status_code = status_code
    return response


PUBLIC_ADDRESS = [(2, 1, 6, "", ("93.184.216.34", 443))]  # what a DNS lookup of a public site returns


@patch("public_api.webhooks.socket.getaddrinfo", return_value=PUBLIC_ADDRESS)
class WebhookTests(PublicApiTestCase):
    def add_endpoint(self, events=None):
        from accounts.tokens import make_token

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(self.business)}")
        response = self.client.post("/v1/dashboard/webhooks/", {"url": "https://hooks.example.com/aerrand", "events": events or ["*"]}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.use(self.key)
        return response.data

    @patch("public_api.webhooks.requests.post", return_value=fake_response(200))
    def test_events_are_sent_signed(self, post, _dns):
        from .webhooks import signature_is_valid

        created = self.add_endpoint()
        self.assertTrue(created["secret"].startswith("aer_whsec_"))
        errand_id = self.create_errand()["errand_id"]
        self.client.post(f"/v1/errands/{errand_id}/simulate")

        sent_types = [call.kwargs["headers"]["Aerrand-Event-Type"] for call in post.call_args_list]
        self.assertEqual(sent_types[0], "errand.payment_confirmed")
        self.assertEqual(sent_types[-1], "errand.delivered")
        last = post.call_args_list[-1].kwargs
        self.assertTrue(signature_is_valid(created["secret"], last["headers"]["Aerrand-Signature"], last["data"]))
        self.assertFalse(signature_is_valid("aer_whsec_wrong", last["headers"]["Aerrand-Signature"], last["data"]))
        self.assertEqual(WebhookAttempt.objects.filter(succeeded=True).count(), len(sent_types))

    @patch("public_api.webhooks.requests.post", return_value=fake_response(200))
    def test_endpoint_only_gets_the_events_it_asked_for(self, post, _dns):
        self.add_endpoint(events=["errand.delivered"])
        errand_id = self.create_errand()["errand_id"]
        self.client.post(f"/v1/errands/{errand_id}/simulate")
        self.assertEqual([c.kwargs["headers"]["Aerrand-Event-Type"] for c in post.call_args_list], ["errand.delivered"])

    @patch("public_api.webhooks.requests.post", return_value=fake_response(500))
    def test_failed_send_is_retried_on_schedule(self, post, _dns):
        from .webhooks import retry_due_webhooks

        self.add_endpoint(events=["errand.payment_confirmed"])
        self.create_errand()
        first = WebhookAttempt.objects.get()
        self.assertFalse(first.succeeded)
        self.assertAlmostEqual(first.next_retry_at, timezone.now() + timedelta(minutes=1), delta=timedelta(seconds=30))

        self.assertEqual(retry_due_webhooks(), 0)  # not due yet
        for expected_attempt in range(2, 8):  # 6 retries
            WebhookAttempt.objects.filter(next_retry_at__isnull=False).update(next_retry_at=timezone.now() - timedelta(seconds=1))
            self.assertEqual(retry_due_webhooks(), 1)
            self.assertEqual(WebhookAttempt.objects.order_by("-attempt").first().attempt, expected_attempt)
        self.assertFalse(WebhookAttempt.objects.filter(next_retry_at__isnull=False).exists())  # gave up after 24 h

    @patch("public_api.webhooks.requests.post", return_value=fake_response(200))
    def test_send_history_and_resend(self, post, _dns):
        from accounts.tokens import make_token

        created = self.add_endpoint()
        self.create_errand()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(self.business)}")
        history = self.client.get(f"/v1/dashboard/webhooks/{created['endpoint']['id']}/deliveries/").data
        self.assertEqual(history[0]["type"], "errand.payment_confirmed")
        self.assertEqual(history[0]["status"], 200)

        resent = self.client.post(f"/v1/dashboard/webhooks/attempts/{history[0]['id']}/resend/").data
        self.assertEqual(resent["attempt"], 2)
        self.assertEqual(resent["eventId"], history[0]["eventId"])
        test = self.client.post(f"/v1/dashboard/webhooks/{created['endpoint']['id']}/test/").data
        self.assertEqual(test["type"], "webhook.test")
        self.assertNotIn("secret", str(self.client.get("/v1/dashboard/webhooks/").data))

    def test_unsafe_urls_are_refused(self, dns):
        from accounts.tokens import make_token

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(self.business)}")
        self.assertEqual(self.client.post("/v1/dashboard/webhooks/", {"url": "http://hooks.example.com/x"}, format="json").status_code, 400)
        dns.return_value = [(2, 1, 6, "", ("10.0.0.5", 443))]  # a private network address
        self.assertEqual(self.client.post("/v1/dashboard/webhooks/", {"url": "https://internal.example.com/x"}, format="json").status_code, 400)


class ApiLogFilterTests(PublicApiTestCase):
    def test_filters(self):
        from accounts.tokens import make_token

        self.client.get("/v1/service-areas")  # 200 with the first key
        second = make_key(self.business, scopes=["quotes:read"], name="Second")
        self.use(second)
        self.client.post("/v1/errands", booking("qt_x"), format="json")  # 403 with the second key

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(self.business)}")
        logs = lambda query="": self.client.get(f"/v1/api-logs/?{query}").data  # noqa: E731
        self.assertEqual(len(logs()), 2)
        self.assertEqual([row["status"] for row in logs("errors=true")], [403])
        self.assertEqual([row["status"] for row in logs(f"key={self.key[:15]}")], [200])

        today = timezone.now()
        self.assertEqual(len(logs(f"from={(today - timedelta(hours=1)).isoformat().replace('+', '%2B')}")), 2)
        self.assertEqual(logs(f"from={(today + timedelta(hours=1)).isoformat().replace('+', '%2B')}"), [])


class RoadDistanceTests(TestCase):
    """routing.road_km asks OSRM, and falls back to a straight line when OSRM can't answer."""

    POINTS = [{"lat": 42.3149, "lng": -83.0364}, {"lat": 42.3201, "lng": -83.0187}]

    @override_settings(ROAD_DISTANCE_ENABLED=True)
    @patch("public_api.routing.requests.get")
    def test_uses_osrm_driving_distance(self, get):
        from .routing import road_km

        get.return_value.json.return_value = {"code": "Ok", "routes": [{"distance": 2345.0}]}
        self.assertAlmostEqual(road_km(self.POINTS), 2.345)
        self.assertIn("/route/v1/driving/-83.0364,42.3149;-83.0187,42.3201", get.call_args.args[0])

    @override_settings(ROAD_DISTANCE_ENABLED=True)
    @patch("public_api.routing.requests.get", side_effect=__import__("requests").ConnectionError())
    def test_falls_back_to_straight_line_when_osrm_is_down(self, _get):
        from .routing import road_km, straight_line_km

        with self.assertLogs("public_api.routing", level="WARNING") as logs:
            km = road_km(self.POINTS)
        self.assertAlmostEqual(km, straight_line_km(42.3149, -83.0364, 42.3201, -83.0187))
        self.assertIn("Using straight-line distance", logs.output[0])


class AdminBusinessTests(PublicApiTestCase):
    def as_admin(self):
        from accounts.admin_api import make_admin_token
        from accounts.models import AerrandAdmin

        admin, _ = AerrandAdmin.objects.get_or_create(username="ops", defaults={"password": "admin-pass-123"})
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_admin_token(admin)}")

    def test_businesses_list_and_suspend(self):
        self.create_errand()
        self.as_admin()
        row = next(b for b in self.client.get("/v1/admin/businesses/").data if b["email"] == "acme@test.dev")
        self.assertEqual(row["status"], "approved")
        self.assertEqual(row["activeKeys"], 1)
        self.assertEqual(row["deliveries"], 1)
        self.assertIsNotNone(row["lastApiUse"])

        suspended = self.client.post(f"/v1/admin/businesses/{row['id']}/suspend/").data
        self.assertEqual(suspended["status"], "suspended")
        self.use(self.key)
        blocked = self.client.get("/v1/service-areas")
        self.assertEqual(blocked.status_code, 412)
        self.assertEqual(blocked.data["error"]["code"], "business_not_approved")
        self.assertIn("suspended", blocked.data["error"]["message"])

        self.as_admin()
        self.assertEqual(self.client.post(f"/v1/admin/businesses/{row['id']}/unsuspend/").data["status"], "approved")
        self.use(self.key)
        self.assertEqual(self.client.get("/v1/service-areas").status_code, 200)

    def test_overview_counts_today(self):
        self.create_errand()
        self.as_admin()
        overview = self.client.get("/v1/admin/overview/").data
        self.assertEqual(overview["deliveriesToday"], 1)
        self.assertGreaterEqual(overview["apiCallsToday"], 2)  # the quote and the booking
        self.assertEqual(overview["failedWebhooksToday"], 0)

    def test_business_token_cannot_use_admin_endpoints(self):
        from accounts.tokens import make_token

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(self.business)}")
        self.assertEqual(self.client.get("/v1/admin/businesses/").status_code, 401)


@override_settings(DEMO_MODE=True)
class ShowcaseTests(APITestCase):
    def setUp(self):
        # Tests run with DEBUG off, which refuses the test server's http:// receiver URL. Skip that check here.
        url_check = patch("public_api.webhooks.url_problem", return_value=None)
        url_check.start()
        self.addCleanup(url_check.stop)

    def route_webhooks_to_this_server(self, url, data, headers, **kwargs):
        """Instead of the internet: deliver the webhook to our own test receiver."""
        path = url.split("testserver", 1)[1]
        extra = {f"HTTP_{name.upper().replace('-', '_')}": value for name, value in headers.items() if name.startswith("Aerrand")}
        return Client().post(path, data, content_type="application/json", **extra)

    def run_step(self, number):
        response = self.client.post("/v1/showcase/step/", {"step": number}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_full_demo_then_reset(self):
        with patch("public_api.webhooks.requests.post", side_effect=self.route_webhooks_to_this_server):
            for number in range(1, 6):
                result = self.run_step(number)
                self.assertTrue(result["done"])
                self.assertTrue(result["calls"])
            last = self.run_step(6)

        self.assertTrue(last["done"])
        self.assertTrue(last["calls"][0]["response"]["signature_valid"])
        self.assertEqual(last["calls"][0]["request"]["body"]["type"], "errand.delivered")

        state = self.client.get("/v1/showcase/state/").data
        self.assertEqual(state["delivery"]["status"], "delivered")
        self.assertEqual(state["notifications"][0]["title"], "Delivered")
        self.assertTrue(all(w["signatureValid"] for w in state["webhooks"]))
        self.assertTrue(state["logs"])

        shown = str([self.run_step(n)["calls"] for n in (6,)])
        self.assertNotIn("aer_whsec_", shown.replace("aer_whsec_••••", ""))  # secrets are masked

        self.client.post("/v1/showcase/reset/")
        self.assertFalse(User.objects.filter(username="showcase-demo@aerrand.dev").exists())
        self.assertEqual(Errand.objects.count(), 0)

    def test_secrets_are_masked_in_step_2(self):
        self.run_step(1)
        calls = self.run_step(2)["calls"]
        self.assertIn("••••", calls[0]["response"]["secret"])
        self.assertIn("••••", calls[1]["response"]["secret"])
        self.assertNotIn("Bearer ey", str(calls))  # the dashboard login token isn't shown

    @override_settings(DEMO_MODE=False)
    def test_showcase_is_off_without_demo_mode(self):
        self.assertEqual(self.client.get("/v1/showcase/state/").status_code, 404)
        self.assertEqual(self.client.post("/v1/showcase/step/", {"step": 1}, format="json").status_code, 404)

    def test_demo_key_stops_working_when_demo_mode_is_off(self):
        from public_api.models import ShowcaseRun
        from public_api.webhooks import decrypt

        self.run_step(1)
        self.run_step(2)
        key = decrypt(ShowcaseRun.objects.get().key_encrypted)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {key}")
        self.assertEqual(self.client.get("/v1/service-areas").status_code, 200)
        with override_settings(DEMO_MODE=False):
            self.assertEqual(self.client.get("/v1/service-areas").status_code, 401)
