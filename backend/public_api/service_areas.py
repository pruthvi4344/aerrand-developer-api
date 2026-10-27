"""The cities Aerrand delivers in. Edit this list to add a city.

PLACEHOLDER - confirm the real service areas with Aerrand.
"""

from .pricing import haversine_km

SERVICE_AREAS = [
    {"slug": "windsor", "name": "Windsor", "province": "ON", "lat": 42.3149, "lng": -83.0364, "radiusKm": 20.0, "active": True},
]

# Change this date whenever you edit SERVICE_AREAS.
SERVICE_AREAS_UPDATED_AT = "2026-10-27T00:00:00Z"


def find_area(lat, lng):
    """The active service area this point is inside, or None."""
    for area in SERVICE_AREAS:
        if area["active"] and haversine_km(lat, lng, area["lat"], area["lng"]) <= area["radiusKm"]:
            return area
    return None


def nearest_area(lat, lng):
    """The closest active area and how far away it is, in km."""
    active = [a for a in SERVICE_AREAS if a["active"]]
    if not active:
        return None, None
    area = min(active, key=lambda a: haversine_km(lat, lng, a["lat"], a["lng"]))
    return area, haversine_km(lat, lng, area["lat"], area["lng"])
