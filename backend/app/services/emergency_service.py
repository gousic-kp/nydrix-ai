"""Automated Emergency Response Orchestrator connecting Eye Monitoring, GPS, Safe Parking, Hazards & Contacts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional
import uuid
from sqlalchemy.orm import Session

from app.db.models import (
    DriverLocation,
    EmergencyEvent,
    EmergencyResponseLog,
    HazardEvent,
    NearbyPlace,
    Notification,
    ParkingRecommendation,
    User,
    VehicleStatus,
)
from app.services.emergency_notifier import dispatch_emergency_notifications
from app.services.maps_places_service import (
    compute_route,
    search_nearby_places,
    validate_coordinates,
)


def _log_step(
    db: Session,
    user_id: int,
    session_id: Optional[int],
    event_id: Optional[int],
    step_name: str,
    status: str,
    details: str,
) -> None:
    db.add(
        EmergencyResponseLog(
            event_id=event_id,
            user_id=user_id,
            session_id=session_id,
            step_name=step_name,
            status=status,
            details=details,
        )
    )


def get_or_create_vehicle_status(db: Session, user_id: int) -> VehicleStatus:
    vs = db.query(VehicleStatus).filter(VehicleStatus.user_id == user_id).first()
    if not vs:
        vs = VehicleStatus(
            user_id=user_id,
            vehicle_connected=False,
            integration_mode="MODE_A_SIMULATED",
            hazard_status="VEHICLE_UNAVAILABLE",
            parking_assist_status="STANDBY",
        )
        db.add(vs)
        db.flush()
    return vs


def request_hazard_lights(
    db: Session,
    user: User,
    requested_state: str,
    mode: str = "MODE_A_SIMULATED",
    session_id: Optional[int] = None,
    event_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Request Smart Hazard Light Activation.
    - MODE_A_SIMULATED: visual web simulation only, clearly labeled SIMULATED.
    - MODE_B_VEHICLE: reports VEHICLE_UNAVAILABLE unless vehicle_connected is confirmed True.
    """
    vs = get_or_create_vehicle_status(db, user.id)
    if mode == "MODE_B_VEHICLE":
        if not vs.vehicle_connected:
            confirmed = "VEHICLE_UNAVAILABLE"
            msg = "Compatible vehicle control interface is not connected; hazard lights were NOT activated."
        else:
            confirmed = requested_state
            msg = f"Authorized vehicle interface confirmed hazard state: {confirmed}."
            vs.last_confirmed_at = datetime.now(timezone.utc)
    else:
        confirmed = "SIMULATED_ACTIVE" if requested_state == "ACTIVE" else "INACTIVE"
        msg = (
            "SIMULATED: Visual hazard light flasher activated in demonstration mode (no real vehicle connected)."
            if requested_state == "ACTIVE"
            else "SIMULATED: Visual hazard light flasher deactivated."
        )

    vs.integration_mode = mode
    vs.hazard_status = confirmed
    he = HazardEvent(
        event_id=event_id,
        user_id=user.id,
        session_id=session_id,
        requested_state=requested_state,
        confirmed_state=confirmed,
        mode=mode,
        status_message=msg,
    )
    db.add(he)
    db.commit()
    return {
        "requested_state": requested_state,
        "confirmed_state": confirmed,
        "mode": mode,
        "is_simulated": mode != "MODE_B_VEHICLE" or not vs.vehicle_connected,
        "message": msg,
        "vehicle_connected": vs.vehicle_connected,
    }


def trigger_emergency_response(
    db: Session,
    user: User,
    session_id: Optional[int],
    eye_closure_duration: float,
    trigger_source: str = "EYE_CLOSURE_10S",
    mode: str = "MODE_A_SIMULATED",
) -> Dict[str, Any]:
    """
    Execute the complete automated emergency workflow when 10s+ continuous eye closure occurs.
    Immediate warning & event creation never block on GPS or Google Maps.
    """
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == user.id).first()
    has_gps = bool(loc and validate_coordinates(loc.latitude, loc.longitude))

    event = EmergencyEvent(
        event_code=f"EMG-{uuid.uuid4().hex[:8].upper()}",
        user_id=user.id,
        session_id=session_id,
        trigger_source=trigger_source,
        eye_closure_duration=round(eye_closure_duration, 2),
        latitude=loc.latitude if has_gps else None,
        longitude=loc.longitude if has_gps else None,
        address=loc.address if has_gps else "GPS unavailable",
        response_status="ACTIVE",
    )
    db.add(event)
    db.flush()

    _log_step(
        db,
        user.id,
        session_id,
        event.id,
        "CRITICAL_EYE_DETECTION",
        "COMPLETED",
        f"Critical emergency triggered ({trigger_source}, closure {eye_closure_duration:.1f}s).",
    )

    parking_label = None
    hospital_label = None
    recommended_parking = None
    recommended_hospital = None
    route_info = None

    if has_gps and loc:
        _log_step(
            db,
            user.id,
            session_id,
            event.id,
            "GPS_RETRIEVAL",
            "COMPLETED",
            f"Retrieved GPS fix ({loc.latitude:.5f}, {loc.longitude:.5f}).",
        )

        # Nearby safe parking
        p_res = search_nearby_places(loc.latitude, loc.longitude, "PARKING", radius_meters=5000)
        if p_res["places"]:
            top_p = p_res["places"][0]
            route_info = compute_route(loc.latitude, loc.longitude, top_p["latitude"], top_p["longitude"])
            parking_label = f"{top_p['name']} ({top_p['address']}, ~{int(top_p['distance_meters'])}m)"
            event.recommended_parking_name = top_p["name"]
            recommended_parking = top_p

            db.add(
                ParkingRecommendation(
                    event_id=event.id,
                    user_id=user.id,
                    place_name=top_p["name"],
                    address=top_p["address"],
                    latitude=top_p["latitude"],
                    longitude=top_p["longitude"],
                    distance_meters=route_info.get("distance_meters", top_p["distance_meters"]),
                    travel_time_seconds=route_info.get("travel_time_seconds", top_p["travel_time_seconds"]),
                    route_polyline=route_info.get("encoded_polyline"),
                    mode=mode,
                    status="RECOMMENDED",
                )
            )
            for item in p_res["places"][:5]:
                db.add(NearbyPlace(user_id=user.id, session_id=session_id, **item))
            _log_step(db, user.id, session_id, event.id, "SAFE_PARKING_SEARCH", "COMPLETED", parking_label)
        else:
            _log_step(
                db,
                user.id,
                session_id,
                event.id,
                "SAFE_PARKING_SEARCH",
                "UNAVAILABLE",
                p_res.get("error") or "No nearby parking found.",
            )

        # Nearby hospital
        h_res = search_nearby_places(loc.latitude, loc.longitude, "HOSPITAL", radius_meters=8000)
        if h_res["places"]:
            top_h = h_res["places"][0]
            hospital_label = f"{top_h['name']} ({top_h['address']})"
            event.recommended_hospital_name = top_h["name"]
            recommended_hospital = top_h
            for item in h_res["places"][:5]:
                db.add(NearbyPlace(user_id=user.id, session_id=session_id, **item))
            _log_step(db, user.id, session_id, event.id, "HOSPITAL_SEARCH", "COMPLETED", hospital_label)
        else:
            _log_step(
                db,
                user.id,
                session_id,
                event.id,
                "HOSPITAL_SEARCH",
                "UNAVAILABLE",
                h_res.get("error") or "No nearby hospitals found.",
            )
    else:
        _log_step(
            db,
            user.id,
            session_id,
            event.id,
            "GPS_RETRIEVAL",
            "UNAVAILABLE",
            "GPS coordinates unavailable; emergency alert displayed without location-based places.",
        )

    # Hazard light request
    hazard_res = request_hazard_lights(
        db=db,
        user=user,
        requested_state="ACTIVE",
        mode=mode,
        session_id=session_id,
        event_id=event.id,
    )
    _log_step(
        db,
        user.id,
        session_id,
        event.id,
        "HAZARD_LIGHT_REQUEST",
        "SIMULATED" if hazard_res["is_simulated"] else "COMPLETED",
        hazard_res["message"],
    )

    # Update vehicle parking assist status
    vs = get_or_create_vehicle_status(db, user.id)
    vs.parking_assist_status = (
        "SIMULATED_PULLOVER_GUIDANCE" if mode == "MODE_A_SIMULATED" else "VEHICLE_UNAVAILABLE"
    )

    # Notify emergency contacts
    notifs = dispatch_emergency_notifications(
        db=db,
        user=user,
        event=event,
        nearby_parking_label=parking_label,
        nearby_hospital_label=hospital_label,
    )
    _log_step(
        db,
        user.id,
        session_id,
        event.id,
        "EMERGENCY_CONTACTS",
        "COMPLETED" if any(n.delivery_status == "SENT" for n in notifs) else "PENDING",
        f"Processed {len(notifs)} emergency notification(s).",
    )

    db.add(
        Notification(
            user_id=user.id,
            category="safety_warning",
            severity="CRITICAL",
            title=f"Emergency Response Activated ({event.event_code})",
            message="NYDRIX AI EMERGENCY ALERT: Possible driver incapacitation detected. Please stop at a safe location as soon as possible.",
        )
    )
    db.commit()
    db.refresh(event)

    return {
        "event": {
            "id": event.id,
            "event_code": event.event_code,
            "trigger_source": event.trigger_source,
            "eye_closure_duration": event.eye_closure_duration,
            "latitude": event.latitude,
            "longitude": event.longitude,
            "address": event.address,
            "response_status": event.response_status,
            "recommended_parking_name": event.recommended_parking_name,
            "recommended_hospital_name": event.recommended_hospital_name,
            "created_at": event.created_at.isoformat(),
        },
        "warning_banner": "CRITICAL EMERGENCY: Prolonged eye closure detected. Please stop driving safely.",
        "parking_alert_message": "NYDRIX AI EMERGENCY ALERT: Possible driver incapacitation detected. Please stop at a safe location as soon as possible.",
        "recommended_parking": recommended_parking,
        "recommended_hospital": recommended_hospital,
        "route": route_info,
        "hazard": hazard_res,
        "notifications": [
            {
                "id": n.id,
                "channel": n.channel,
                "recipient": n.recipient,
                "delivery_status": n.delivery_status,
                "provider_response": n.provider_response,
            }
            for n in notifs
        ],
    }
