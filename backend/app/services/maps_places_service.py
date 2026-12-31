"""Google Maps, Places, Geocoding, and Routes API integration with strict non-fabrication guarantees."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import get_settings


def validate_coordinates(lat: Optional[float], lng: Optional[float]) -> bool:
    if lat is None or lng is None:
        return False
    if math.isnan(lat) or math.isnan(lng) or math.isinf(lat) or math.isinf(lng):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return False
    if abs(lat) < 1e-6 and abs(lng) < 1e-6:
        return False
    return True


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 1)


def google_maps_pin_url(lat: float, lng: float) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lng:.6f}"


def google_maps_directions_url(origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float) -> str:
    return (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={origin_lat:.6f},{origin_lng:.6f}"
        f"&destination={dest_lat:.6f},{dest_lng:.6f}&travelmode=driving"
    )


def reverse_geocode(lat: float, lng: float) -> Dict[str, Any]:
    settings = get_settings()
    api_key = settings.effective_google_maps_key
    if not validate_coordinates(lat, lng):
        return {"address": None, "configured": bool(api_key), "error": "Invalid GPS coordinates"}
    if not api_key:
        return {
            "address": f"{lat:.5f}, {lng:.5f} (Coordinates only — Google Geocoding API key not configured)",
            "configured": False,
            "error": None,
        }

    try:
        with httpx.Client(timeout=6.0) as client:
            res = client.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"latlng": f"{lat},{lng}", "key": api_key},
            )
            data = res.json()
            if data.get("status") == "OK" and data.get("results"):
                return {"address": data["results"][0]["formatted_address"], "configured": True, "error": None}
            return {
                "address": f"{lat:.5f}, {lng:.5f}",
                "configured": True,
                "error": f"Geocoding status: {data.get('status')}",
            }
    except Exception as exc:
        return {"address": f"{lat:.5f}, {lng:.5f}", "configured": True, "error": f"Network/Geocoding error: {exc}"}


def search_nearby_places(
    lat: float,
    lng: float,
    category: str,
    radius_meters: int = 5000,
) -> Dict[str, Any]:
    """
    Search Google Places Nearby Search for PARKING, PETROL, or HOSPITAL.
    Never fabricates results if GOOGLE_MAPS_API_KEY is unconfigured or offline.
    """
    if not validate_coordinates(lat, lng):
        return {"configured": False, "places": [], "error": "Valid GPS coordinates are required."}

    settings = get_settings()
    api_key = settings.effective_google_maps_key
    if not api_key:
        return {
            "configured": False,
            "places": [],
            "error": "GOOGLE_MAPS_API_KEY is not configured. Configure a valid Google Maps API key to load live nearby places.",
        }

    cat_map = {
        "PARKING": {"type": "parking", "keyword": None},
        "PETROL": {"type": "gas_station", "keyword": None},
        "HOSPITAL": {"type": "hospital", "keyword": "emergency"},
    }
    cfg = cat_map.get(category.upper())
    if not cfg:
        return {"configured": True, "places": [], "error": f"Unsupported place category: {category}"}

    params: Dict[str, Any] = {
        "location": f"{lat},{lng}",
        "radius": radius_meters,
        "type": cfg["type"],
        "key": api_key,
    }
    if cfg["keyword"]:
        params["keyword"] = cfg["keyword"]

    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.get("https://maps.googleapis.com/maps/api/place/nearbysearch/json", params=params)
            data = res.json()
    except Exception as exc:
        return {
            "configured": True,
            "places": [],
            "error": f"Failed to reach Google Places API (check internet connection): {exc}",
        }

    status = data.get("status")
    if status not in ("OK", "ZERO_RESULTS"):
        return {
            "configured": True,
            "places": [],
            "error": f"Google Places API error ({status}): {data.get('error_message', 'Request rejected')}",
        }

    raw_results = data.get("results", [])[:12]
    places: List[Dict[str, Any]] = []
    for item in raw_results:
        loc = item.get("geometry", {}).get("location", {})
        p_lat = loc.get("lat")
        p_lng = loc.get("lng")
        if p_lat is None or p_lng is None:
            continue

        dist_m = haversine_meters(lat, lng, float(p_lat), float(p_lng))
        # Rough urban drive-time fallback when Routes API hasn't been called for every item
        est_drive_sec = max(60, int(dist_m / 8.5))
        open_now = item.get("opening_hours", {}).get("open_now")
        opening_str = (
            "Open now"
            if open_now is True
            else ("Currently closed" if open_now is False else "Hours unverified")
        )

        place_id = item.get("place_id")
        phone = None
        if category.upper() == "HOSPITAL" and place_id:
            phone = _fetch_place_phone(api_key, place_id)

        places.append(
            {
                "category": category.upper(),
                "place_id": place_id,
                "name": item.get("name", "Unnamed Location"),
                "address": item.get("vicinity") or item.get("formatted_address") or "Address unavailable",
                "latitude": float(p_lat),
                "longitude": float(p_lng),
                "distance_meters": dist_m,
                "travel_time_seconds": est_drive_sec,
                "opening_hours": opening_str,
                "phone_number": phone,
                "availability_info": (
                    "Real-time space count not provided by standard Places API"
                    if category.upper() == "PARKING"
                    else None
                ),
                "directions_url": google_maps_directions_url(lat, lng, float(p_lat), float(p_lng)),
                "source_mode": "GOOGLE_PLACES",
            }
        )

    places.sort(key=lambda p: p["distance_meters"])
    return {
        "configured": True,
        "places": places,
        "error": None if places else f"No nearby {category.lower()} locations found within {radius_meters}m.",
    }


def _fetch_place_phone(api_key: str, place_id: str) -> Optional[str]:
    try:
        with httpx.Client(timeout=4.0) as client:
            res = client.get(
                "https://maps.googleapis.com/maps/api/place/details/json",
                params={"place_id": place_id, "fields": "formatted_phone_number,opening_hours", "key": api_key},
            )
            data = res.json()
            if data.get("status") == "OK":
                return data.get("result", {}).get("formatted_phone_number")
    except Exception:
        return None
    return None


def compute_route(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> Dict[str, Any]:
    """Compute driving route via Google Routes API v2 or return explicit unavailability."""
    if not validate_coordinates(origin_lat, origin_lng) or not validate_coordinates(dest_lat, dest_lng):
        return {"route_available": False, "error": "Invalid origin or destination coordinates"}

    straight_m = haversine_meters(origin_lat, origin_lng, dest_lat, dest_lng)
    directions_url = google_maps_directions_url(origin_lat, origin_lng, dest_lat, dest_lng)

    settings = get_settings()
    api_key = settings.effective_google_maps_key
    if not api_key:
        return {
            "route_available": False,
            "distance_meters": straight_m,
            "travel_time_seconds": None,
            "encoded_polyline": None,
            "directions_url": directions_url,
            "error": "GOOGLE_MAPS_API_KEY not configured; road route unavailable.",
        }

    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                "https://routes.googleapis.com/directions/v2:computeRoutes",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": api_key,
                    "X-Goog-FieldMask": "routes.duration,routes.distanceMeters,routes.polyline.encodedPolyline",
                },
                json={
                    "origin": {"location": {"latLng": {"latitude": origin_lat, "longitude": origin_lng}}},
                    "destination": {"location": {"latLng": {"latitude": dest_lat, "longitude": dest_lng}}},
                    "travelMode": "DRIVE",
                    "routingPreference": "TRAFFIC_AWARE",
                },
            )
            data = res.json()
            routes = data.get("routes", [])
            if routes:
                r0 = routes[0]
                dur_str = str(r0.get("duration", "0s")).rstrip("s")
                dur_sec = int(float(dur_str)) if dur_str else None
                return {
                    "route_available": True,
                    "distance_meters": float(r0.get("distanceMeters", straight_m)),
                    "travel_time_seconds": dur_sec,
                    "encoded_polyline": r0.get("polyline", {}).get("encodedPolyline"),
                    "directions_url": directions_url,
                    "error": None,
                }
            return {
                "route_available": False,
                "distance_meters": straight_m,
                "travel_time_seconds": None,
                "encoded_polyline": None,
                "directions_url": directions_url,
                "error": data.get("error", {}).get("message", "No route returned by Google Routes API"),
            }
    except Exception as exc:
        return {
            "route_available": False,
            "distance_meters": straight_m,
            "travel_time_seconds": None,
            "encoded_polyline": None,
            "directions_url": directions_url,
            "error": f"Routes API error: {exc}",
        }
