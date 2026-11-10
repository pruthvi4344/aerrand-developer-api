"""Driving distance for quotes. To use another map service later, change road_km() only.

We ask OSRM (router.project-osrm.org, free, based on OpenStreetMap). If it's off
(settings.ROAD_DISTANCE_ENABLED), slow, or down, we fall back to the straight-line distance
and log a warning, so quotes always work.
"""

import logging
import math

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

OSRM_TIMEOUT_SECONDS = 5


def straight_line_km(lat1, lng1, lat2, lng2):
    """Distance between two points on Earth, in km, as the crow flies (haversine)."""
    lat1, lng1, lat2, lng2 = map(math.radians, [float(lat1), float(lng1), float(lat2), float(lng2)])
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def road_km(points):
    """Driving distance in km through the points in order: [{"lat": .., "lng": ..}, ...]."""
    if settings.ROAD_DISTANCE_ENABLED:
        try:
            # OSRM wants "lng,lat;lng,lat;..." and answers with the distance in metres.
            coordinates = ";".join(f"{float(p['lng'])},{float(p['lat'])}" for p in points)
            url = f"{settings.OSRM_URL}/route/v1/driving/{coordinates}?overview=false"
            data = requests.get(url, timeout=OSRM_TIMEOUT_SECONDS).json()
            if data.get("code") == "Ok":
                return data["routes"][0]["distance"] / 1000
            logger.warning("OSRM couldn't route these points (%s). Using straight-line distance.", data.get("code"))
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            logger.warning("OSRM is unavailable (%s). Using straight-line distance.", type(exc).__name__)
    return sum(straight_line_km(a["lat"], a["lng"], b["lat"], b["lng"]) for a, b in zip(points, points[1:]))
