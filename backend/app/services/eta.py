"""Estimated delivery time logic."""
import math


EARTH_RADIUS_KM = 6371.0
DELIVERY_SPEED_KMH = 20.0
ROAD_DISTANCE_FACTOR = 1.25


def haversine_distance(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    c = 2 * math.asin(math.sqrt(a))

    return EARTH_RADIUS_KM * c


def estimate_travel_minutes(distance_km: float) -> float:
    estimated_road_distance = (
        distance_km * ROAD_DISTANCE_FACTOR
    )

    return (
        estimated_road_distance / DELIVERY_SPEED_KMH
    ) * 60


def calculate_eta(
    prep_minutes: int,
    distance_km: float,
) -> int:

    travel_minutes = estimate_travel_minutes(distance_km)

    return math.ceil(prep_minutes + travel_minutes)