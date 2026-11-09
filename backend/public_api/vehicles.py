"""Vehicles and how much each one can carry. Edit this file to change the fleet.

Space is measured in "cargo units": each parcel size takes a fixed number of units, and
each vehicle carries up to a fixed number of units.

PLACEHOLDER - confirm the real sizes and capacities with Aerrand.
"""

from decimal import Decimal

# Space each parcel size takes.
CARGO_UNITS = {"small": Decimal("0.5"), "medium": Decimal("1.0"), "large": Decimal("2.0"), "xl": Decimal("4.0")}

# Every vehicle type in Aerrand's document, smallest first, with how many cargo units it carries.
VEHICLE_CAPACITY = {
    "scooter": Decimal("2"),
    "motorcycle": Decimal("4"),
    "car": Decimal("8"),
    "van": Decimal("20"),
    "truck": Decimal("40"),
}

# The vehicles Aerrand offers right now. Only these are recommended or shown as options,
# but a booking may still ask for any type in VEHICLE_CAPACITY.
OFFERED_VEHICLES = ["scooter", "car", "van", "truck"]

VEHICLE_TYPES = list(VEHICLE_CAPACITY)


def cargo_units(parcels):
    """Total space for parcel counts like {"small": 2, "medium": 1}."""
    return sum((CARGO_UNITS[size] * count for size, count in parcels.items()), Decimal("0"))


def fits(vehicle, units):
    return units <= VEHICLE_CAPACITY[vehicle]


def recommended_vehicle(units):
    """The smallest offered vehicle the load fits in, or None if it's too big for all of them."""
    for vehicle in OFFERED_VEHICLES:
        if fits(vehicle, units):
            return vehicle
    return None


def too_big_for_every_vehicle(units):
    return recommended_vehicle(units) is None


def vehicle_options(units):
    """Each offered vehicle and whether this load fits in it (shown in the quote)."""
    return [{"vehicle": v, "fits": fits(v, units), "capacityUnits": float(VEHICLE_CAPACITY[v])} for v in OFFERED_VEHICLES]
