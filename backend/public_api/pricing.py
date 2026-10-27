"""All quote maths for POST /v1/quotes. Money is worked out with Decimal and rounded to cents.

Distance is a straight line between points (haversine), not a driving route. No maps API yet.
"""

import math
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# PLACEHOLDER - confirm real numbers with Aerrand.
# The route numbers reproduce the example in the Aerrand API document (2 stops, 9.84 km -> $24.92).
# ---------------------------------------------------------------------------
HST_RATE = Decimal("0.13")

# Route quote (one pickup, 1-5 stops)
FIRST_STOP_BASE = Decimal("6.00")
EXTRA_STOP_BASE = Decimal("5.50")
FREE_KM = Decimal("3.0")
PRICE_PER_KM = Decimal("1.25")
SIZE_ADD_ON = {"small": Decimal("0.00"), "medium": Decimal("2.00"), "large": Decimal("4.00"), "xl": Decimal("8.00")}
PARCELS_INCLUDED_PER_STOP = 4
HANDLING_FEE_PER_EXTRA_PARCEL = Decimal("1.00")
VAN_VOLUME_SURCHARGE = Decimal("10.00")
MAX_STOPS = 5

# Space each parcel size takes, and how much each vehicle carries (in the same "cargo units").
CARGO_UNITS = {"small": Decimal("0.5"), "medium": Decimal("1.0"), "large": Decimal("2.0"), "xl": Decimal("4.0")}
VEHICLE_CAPACITY = [("scooter", Decimal("2")), ("motorcycle", Decimal("4")), ("car", Decimal("8")), ("van", Decimal("20"))]
CAR_CAPACITY = Decimal("8")
VAN_CAPACITY = Decimal("20")

# Parcel quote (one pickup -> one drop-off)
PARCEL_BASE = Decimal("6.00")
PARCEL_PRICE_PER_KM = Decimal("0.825")
PARCEL_SIZE_ADD_ON = {"small": Decimal("0.00"), "medium": Decimal("2.00"), "large": Decimal("4.00"), "xl": Decimal("8.00")}
RUSH_HOUR_SURCHARGE = Decimal("1.00")  # 7-9 am and 4-6 pm, Windsor time
NIGHT_SURCHARGE = Decimal("2.00")  # 10 pm - 6 am, Windsor time
PRIORITY_MULTIPLIER = Decimal("1.25")
AVERAGE_SPEED_KMH = 30
# Aerrand Guard fee by declared value: (up to this value, band name, fee)
GUARD_BANDS = [(Decimal("100"), "low", Decimal("5.00")), (Decimal("500"), "mid", Decimal("12.00"))]
GUARD_HIGH_FEE = Decimal("25.00")
# Weight in pounds -> size tier, when the size is sent as a number
WEIGHT_LIMITS_LBS = [(5, "small"), (15, "medium"), (30, "large")]
LOCAL_TIME = ZoneInfo("America/Toronto")

PARCEL_SIZES = ["small", "medium", "large", "xl"]


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line distance between two points on Earth, in km."""
    lat1, lng1, lat2, lng2 = map(math.radians, [float(lat1), float(lng1), float(lat2), float(lng2)])
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def money(value):
    """Round to cents."""
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cents(value):
    return int(money(value) * 100)


def size_from_weight(pounds):
    for limit, size in WEIGHT_LIMITS_LBS:
        if pounds <= limit:
            return size
    return "xl"


def route_quote(pickup, stops):
    """Price one pickup and 1-5 stops. stops = [{"lat", "lng", "parcels": {"small": 2, ...}}]."""
    # Distance: pickup -> stop 1 -> stop 2 -> ... in the order given.
    points = [pickup] + stops
    km = sum(haversine_km(a["lat"], a["lng"], b["lat"], b["lng"]) for a, b in zip(points, points[1:]))
    route_km = Decimal(str(round(km, 2)))

    total_parcels = 0
    size_add_on = Decimal("0")
    handling = Decimal("0")
    cargo_units = Decimal("0")
    for stop in stops:
        stop_parcels = 0
        for size, count in stop["parcels"].items():
            stop_parcels += count
            size_add_on += SIZE_ADD_ON[size] * count
            cargo_units += CARGO_UNITS[size] * count
        total_parcels += stop_parcels
        handling += max(0, stop_parcels - PARCELS_INCLUDED_PER_STOP) * HANDLING_FEE_PER_EXTRA_PARCEL

    drop_base = FIRST_STOP_BASE + EXTRA_STOP_BASE * (len(stops) - 1)
    distance_charge = max(Decimal("0"), route_km - FREE_KM) * PRICE_PER_KM
    requires_cargo_vehicle = cargo_units > CAR_CAPACITY
    volume_surcharge = VAN_VOLUME_SURCHARGE if requires_cargo_vehicle else Decimal("0")

    # The smallest vehicle the load fits in.
    recommended = "van"
    for vehicle, capacity in VEHICLE_CAPACITY:
        if cargo_units <= capacity:
            recommended = vehicle
            break

    route_price = money(drop_base) + money(distance_charge) + money(size_add_on) + money(handling) + money(volume_surcharge)
    hst = money(route_price * HST_RATE)
    charge_total = route_price + hst

    return {
        "currency": "CAD",
        "stopCount": len(stops),
        "totalParcels": total_parcels,
        "routeKm": float(route_km),
        "dropBaseTotal": float(money(drop_base)),
        "distanceCharge": float(money(distance_charge)),
        "sizeAddOnTotal": float(money(size_add_on)),
        "handlingTotal": float(money(handling)),
        "volumeSurcharge": float(money(volume_surcharge)),
        "routePrice": float(route_price),
        "hstRate": float(HST_RATE),
        "hst": float(hst),
        "chargeTotal": float(charge_total),
        "amount_cents": cents(charge_total),
        "recommendedVehicle": recommended,
        "requiresCargoVehicle": requires_cargo_vehicle,
        "totalCargoUnits": float(cargo_units),
        "overVanCapacity": cargo_units > VAN_CAPACITY,
    }


def time_surcharge(when):
    """('rush' | 'night' | None, rush amount, night amount) for a delivery at this time."""
    hour = when.astimezone(LOCAL_TIME).hour
    if 7 <= hour < 9 or 16 <= hour < 18:
        return "rush", RUSH_HOUR_SURCHARGE, Decimal("0")
    if hour >= 22 or hour < 6:
        return "night", Decimal("0"), NIGHT_SURCHARGE
    return None, Decimal("0"), Decimal("0")


def guard_fee(declared_value):
    """(band, fee) for Aerrand Guard, or (None, 0) when no value is declared."""
    if not declared_value:
        return None, Decimal("0")
    for limit, band, fee in GUARD_BANDS:
        if declared_value <= limit:
            return band, fee
    return "high", GUARD_HIGH_FEE


def parcel_quote(pickup, dropoff, size, priority, declared_value, when):
    """Price one pickup -> one drop-off. size is a tier name; when is the delivery time (datetime)."""
    km = Decimal(str(round(haversine_km(pickup["lat"], pickup["lng"], dropoff["lat"], dropoff["lng"]), 2)))
    distance_add_on = money(km * PARCEL_PRICE_PER_KM)
    size_add_on = PARCEL_SIZE_ADD_ON[size]
    label, rush, night = time_surcharge(when)
    time_add_on = Decimal("0")  # PLACEHOLDER - no time-based add-on yet

    delivery_fee = PARCEL_BASE + distance_add_on + size_add_on + rush + night + time_add_on
    if priority:
        delivery_fee = delivery_fee * PRIORITY_MULTIPLIER
    delivery_fee = money(delivery_fee)

    band, guard = guard_fee(declared_value)
    item_value_held = money(declared_value or 0)
    hst = money((delivery_fee + guard) * HST_RATE)  # the held item value is escrow, not taxed
    total = delivery_fee + guard + hst + item_value_held

    return {
        "currency": "CAD",
        "size_category": size,
        "distanceKm": float(km),
        "estimatedTimeMinutes": round(float(km) / AVERAGE_SPEED_KMH * 60, 1),
        "deliveryFee": float(delivery_fee),
        "guardFee": float(guard),
        "itemValueHeld": float(item_value_held),
        "hstRate": float(HST_RATE),
        "hst": float(hst),
        "totalDueAtBooking": float(total),
        "amount_cents": cents(total),
        "breakdown": {
            "base": float(PARCEL_BASE),
            "distanceAddOn": float(distance_add_on),
            "sizeAddOn": float(size_add_on),
            "surchargeLabel": label,
            "rushHourSurcharge": float(rush),
            "nightSurcharge": float(night),
            "timeAddOn": float(time_add_on),
            "priorityMultiplierApplied": bool(priority),
            "guardActive": band is not None,
            "guardValueBand": band,
        },
    }

