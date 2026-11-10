"""Pretend driver for test deliveries: POST /v1/errands/{id}/simulate (test keys only).

How it runs: one background thread per simulation (background.py) that sleeps
settings.SIMULATION_STEP_SECONDS between steps. We chose a thread over "advance one step per
request" because the delivery then moves on, and its webhooks fire, even when nobody is
polling, which is what a real driver does. If the server restarts mid-way the simulation
just stops; simulate again to finish it.
"""

import time

from django.conf import settings
from django.utils import timezone

from . import lifecycle
from .background import run_in_background
from .errors import ApiError
from .models import Errand
from .shapes import iso

# A few pretend drivers. One is picked per errand, so the same errand always gets the same driver.
FAKE_DRIVERS = [
    {"name": "Sam O.", "phone": "+15195550101", "rating": 4.9, "plate_number": "CXYZ 123", "total_deliveries": 218},
    {"name": "Priya S.", "phone": "+15195550102", "rating": 4.8, "plate_number": "BKRT 482", "total_deliveries": 141},
    {"name": "Marcus L.", "phone": "+15195550103", "rating": 4.7, "plate_number": "DLMN 907", "total_deliveries": 96},
    {"name": "Aisha K.", "phone": "+15195550104", "rating": 5.0, "plate_number": "CPLR 315", "total_deliveries": 302},
]

VEHICLE_MODELS = {
    "scooter": "Honda Ruckus",
    "motorcycle": "Yamaha MT-03",
    "car": "Toyota Corolla",
    "van": "Ford Transit",
    "truck": "Isuzu NPR",
}

# (status, timeline state, webhook event, how far along the route the driver is: 0 = pickup, 1 = drop-off)
# "picked_up" has no webhook of its own in Aerrand's document; errand.in_transit covers it.
STEPS = [
    ("accepted", "AERRANDER_ASSIGNED", "errand.accepted", -0.2),
    ("arrived", "AT_PICKUP_LOADING", "errand.arrived_pickup", 0.0),
    ("picked_up", "PICKED_UP", None, 0.0),
    ("in_transit", "ROUTE_IN_PROGRESS", "errand.in_transit", 0.25),
    ("arrived_dropoff", "AT_DROPOFF", "errand.arrived_dropoff", 1.0),
    ("delivered", "DELIVERED", "errand.delivered", 1.0),
]
# Extra position updates while on the way (no new status).
IN_TRANSIT_POSITIONS = [0.5, 0.75]

CAN_START_FROM = ["pending", "broadcasted"]


def fake_driver(errand):
    driver = FAKE_DRIVERS[errand.errand_id.int % len(FAKE_DRIVERS)]
    vehicle = errand.vehicle_type or "car"
    return {
        "id": f"drv_test_{errand.errand_id.hex[:8]}",
        "image": None,
        "vehicle_type": vehicle,
        "vehicle_model": VEHICLE_MODELS.get(vehicle, "Toyota Corolla"),
        "verified": True,
        "city": "Windsor",
        **driver,
    }


def position(errand, fraction):
    """A point `fraction` of the way from pickup to drop-off (straight line, good enough to move a map pin)."""
    lat1, lng1 = float(errand.pickup["lat"]), float(errand.pickup["lng"])
    lat2, lng2 = float(errand.dropoff["lat"]), float(errand.dropoff["lng"])
    return {
        "lat": round(lat1 + (lat2 - lat1) * fraction, 6),
        "lng": round(lng1 + (lng2 - lng1) * fraction, 6),
        "heading": 0.0,
        "updated_at": iso(timezone.now()),
    }


def start_simulation(errand, proof_photo_url, step_seconds=None):
    """Check the errand can be simulated, then run the steps in the background.

    step_seconds: pause between steps (default settings.SIMULATION_STEP_SECONDS).
    """
    if step_seconds is None:
        step_seconds = settings.SIMULATION_STEP_SECONDS
    if not errand.test_mode:
        raise ApiError(403, "test_key_required", "Simulation only works for test errands. Use a test key.")
    if not errand.payment_status or errand.status not in CAN_START_FROM:
        raise ApiError(
            409,
            "simulation_not_allowed",
            f"Only paid errands waiting for a driver can be simulated. This one is {errand.status}.",
        )
    # Mark it as simulating. The filter stops two simulations of the same errand running at once.
    if not Errand.objects.filter(pk=errand.pk, simulating=False).update(simulating=True):
        raise ApiError(409, "simulation_not_allowed", "This errand is already being simulated.")
    run_in_background(run_simulation, errand.pk, proof_photo_url, step_seconds)


def run_simulation(errand_pk, proof_photo_url, step_seconds):
    try:
        for status, state, event, fraction in STEPS:
            time.sleep(step_seconds)
            errand = Errand.objects.get(pk=errand_pk)
            if errand.status == "cancelled":
                return  # the business cancelled it while the driver was on the way
            apply_step(errand, status, fraction, proof_photo_url)
            lifecycle.move_to(errand, status, state, event)

            if status == "in_transit":
                for extra in IN_TRANSIT_POSITIONS:
                    time.sleep(step_seconds / 2)
                    errand = Errand.objects.get(pk=errand_pk)
                    errand.driver_location = position(errand, extra)
                    errand.save()
    finally:
        Errand.objects.filter(pk=errand_pk).update(simulating=False)


def apply_step(errand, status, fraction, proof_photo_url):
    """Set the driver, position and times that go with this step (saved by lifecycle.move_to)."""
    now = timezone.now()
    errand.driver_location = position(errand, fraction)
    if status == "accepted":
        errand.driver = fake_driver(errand)
        errand.accepted_at = now
    elif status == "picked_up":
        errand.started_at = now
    elif status == "delivered":
        errand.completed_at = now
        errand.proof_of_delivery = {"photo_url": proof_photo_url, "uploaded_at": iso(now)}
