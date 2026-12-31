import math
from typing import Dict, Any, Optional

EARTH_RADIUS_M = 6_371_000.0


def haversine_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance between two GPS coordinates in meters."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_M * c, 2)


def verify_geofence(
    user_lat: float,
    user_lng: float,
    office_lat: float,
    office_lng: float,
    allowed_radius_m: float = 100.0,
    accuracy_m: float = 15.0,
    prev_lat: Optional[float] = None,
    prev_lng: Optional[float] = None,
    prev_minutes_ago: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Validate GPS coordinates against the configured office geofence.
    Note: Browser geolocation API cannot completely prevent OS-level GPS spoofing.
    We record accuracy and flag basic technical anomalies (exact zero coords,
    unrealistic accuracy, or impossible travel speed since prior punch).
    """
    distance = haversine_distance_meters(user_lat, user_lng, office_lat, office_lng)
    warnings = []

    if user_lat == 0.0 and user_lng == 0.0:
        warnings.append("Null Island (0, 0) coordinates reported.")

    if accuracy_m == 0.0:
        warnings.append("Suspiciously perfect 0m GPS accuracy reported.")
    elif accuracy_m > 200.0:
        warnings.append(f"Low GPS accuracy ({round(accuracy_m)}m). Move outdoors or enable high-accuracy GPS.")

    if prev_lat is not None and prev_lng is not None and prev_minutes_ago and prev_minutes_ago > 0:
        jump_m = haversine_distance_meters(prev_lat, prev_lng, user_lat, user_lng)
        speed_kmh = (jump_m / 1000.0) / (prev_minutes_ago / 60.0)
        if speed_kmh > 300.0 and jump_m > 5000:
            warnings.append(f"Impossible location jump detected ({round(speed_kmh)} km/h since last punch).")

    within_radius = distance <= allowed_radius_m
    if not within_radius:
        gps_status = "outside"
    elif any("Impossible" in w or "Null Island" in w or "Suspiciously" in w for w in warnings):
        gps_status = "suspicious"
    else:
        gps_status = "verified"

    return {
        "within_radius": within_radius,
        "distance_meters": distance,
        "allowed_radius_meters": allowed_radius_m,
        "accuracy_meters": round(accuracy_m, 1),
        "gps_status": gps_status,
        "warnings": warnings,
    }
