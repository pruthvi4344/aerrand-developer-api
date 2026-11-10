from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import AerrandUser
from developer.models import SCOPES
from developer.views import create_api_key

from .models import Errand, Quote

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


class DashboardAerrandTests(PublicApiTestCase):
    """GET /v1/aerrands/ with the dashboard login token."""

    def dashboard(self, user, query=""):
        from accounts.tokens import make_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user)}")
        return self.client.get(f"/v1/aerrands/{query}")

    def test_api_booking_shows_with_the_key_that_booked_it(self):
        created = self.create_errand()
        response = self.dashboard(self.business, "?test=true")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        row = response.data[0]
        self.assertEqual(row["id"], created["errand_id"])
        self.assertEqual(row["externalReference"], "SHOP-1")
        self.assertEqual(row["customer"], "Jordan")
        self.assertEqual(row["keyName"], "Server")
        self.assertTrue(row["keyPrefix"].startswith("aer_test_"))
        self.assertTrue(row["testMode"])

    def test_test_bookings_hidden_unless_asked_for(self):
        self.create_errand()
        self.assertEqual(self.dashboard(self.business).data, [])

    def test_each_business_sees_only_its_own(self):
        self.create_errand()
        other = make_business("other@test.dev")
        self.assertEqual(self.dashboard(other, "?test=true").data, [])

    def test_api_key_is_not_accepted(self):
        self.assertEqual(self.client.get("/v1/aerrands/").status_code, 401)
