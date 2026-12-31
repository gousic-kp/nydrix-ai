"""GPS Tracking, Google Places/Routes, Emergency Response, Contacts & Vehicle Assistance APIs."""

from datetime import datetime, timezone
import json
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, get_user_from_token_str
from app.db.database import SessionLocal, get_db
from app.db.models import (
    DriverLocation,
    EmergencyContact,
    EmergencyEvent,
    EmergencyNotification,
    EmergencyResponseLog,
    HazardEvent,
    LocationHistory,
    NearbyPlace,
    ParkingRecommendation,
    User,
)
from app.services.emergency_notifier import dispatch_emergency_notifications, retry_notification
from app.services.emergency_service import (
    get_or_create_vehicle_status,
    request_hazard_lights,
    trigger_emergency_response,
)
from app.services.maps_places_service import (
    compute_route,
    google_maps_pin_url,
    reverse_geocode,
    search_nearby_places,
    validate_coordinates,
)

router = APIRouter(tags=["GPS, Maps & Emergency Response"])

# Connected WebSocket clients keyed by user_id
_emergency_ws_clients: Dict[int, list[WebSocket]] = {}


async def broadcast_emergency_update(user_id: int, payload: dict) -> None:
    conns = _emergency_ws_clients.get(user_id, [])
    alive = []
    for ws in conns:
        try:
            await ws.send_json(payload)
            alive.append(ws)
        except Exception:
            pass
    _emergency_ws_clients[user_id] = alive


class LocationStartRequest(BaseModel):
    session_id: Optional[int] = None


class LocationUpdateRequest(BaseModel):
    session_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy_meters: Optional[float] = Field(None, ge=0.0)
    heading_deg: Optional[float] = Field(None, ge=0.0, le=360.0)
    speed_mps: Optional[float] = Field(None, ge=0.0)
    gps_status: str = Field(default="ACTIVE")  # ACTIVE | PERMISSION_DENIED | UNAVAILABLE | INVALID


class RouteQueryRequest(BaseModel):
    origin_lat: float
    origin_lng: float
    dest_lat: float
    dest_lng: float


class EmergencyTriggerRequest(BaseModel):
    session_id: Optional[int] = None
    eye_closure_duration: float = Field(default=10.0, ge=0.0)
    trigger_source: str = Field(default="EYE_CLOSURE_10S")
    mode: str = Field(default="MODE_A_SIMULATED", pattern="^(MODE_A_SIMULATED|MODE_B_VEHICLE)$")


class EmergencyAcknowledgeRequest(BaseModel):
    event_id: int


class NotifyContactsRequest(BaseModel):
    event_id: Optional[int] = None
    retry_notification_id: Optional[int] = None


class EmergencyContactCreateRequest(BaseModel):
    contact_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str = Field(..., min_length=6, max_length=32)
    email: EmailStr
    relationship_label: str = Field(default="Family", max_length=64)
    notification_preference: str = Field(default="SMS_AND_EMAIL", pattern="^(SMS_AND_EMAIL|SMS_ONLY|EMAIL_ONLY)$")
    consent_granted: bool = False


class HazardRequestPayload(BaseModel):
    requested_state: str = Field(..., pattern="^(ACTIVE|INACTIVE)$")
    mode: str = Field(default="MODE_A_SIMULATED", pattern="^(MODE_A_SIMULATED|MODE_B_VEHICLE)$")
    session_id: Optional[int] = None
    event_id: Optional[int] = None


class ParkingAssistanceRequest(BaseModel):
    mode: str = Field(default="MODE_A_SIMULATED", pattern="^(MODE_A_SIMULATED|MODE_B_VEHICLE)$")
    place_name: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    session_id: Optional[int] = None
    event_id: Optional[int] = None


@router.get("/api/emergency/config-status")
def get_emergency_config_status(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    integrations = settings.external_integrations
    return {
        "integrations": integrations,
        "google_maps_js_key": settings.effective_google_maps_key if integrations["maps_api_configured"] else None,
        "notice": (
            "Google Maps API key is not configured on backend; live Places/Routes queries will report missing key instead of fabricating locations."
            if not integrations["maps_api_configured"]
            else "Google Maps Platform API key configured."
        ),
    }


@router.post("/api/location/start")
def start_location_tracking(
    payload: LocationStartRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()
    if not loc:
        loc = DriverLocation(user_id=current_user.id)
        db.add(loc)
    loc.session_id = payload.session_id if payload else loc.session_id
    loc.tracking_active = True
    if loc.gps_status == "INACTIVE":
        loc.gps_status = "AWAITING_FIX"
    db.commit()
    db.refresh(loc)
    return {"success": True, "tracking_active": True, "gps_status": loc.gps_status}


@router.post("/api/location/stop")
def stop_location_tracking(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()
    if loc:
        loc.tracking_active = False
        loc.gps_status = "INACTIVE"
        db.commit()
    return {"success": True, "tracking_active": False, "gps_status": "INACTIVE"}


@router.post("/api/location/update")
def update_driver_location(
    payload: LocationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()
    if not loc:
        loc = DriverLocation(user_id=current_user.id)
        db.add(loc)

    if payload.gps_status in ("PERMISSION_DENIED", "UNAVAILABLE", "INVALID"):
        loc.gps_status = payload.gps_status
        loc.tracking_active = False
        db.commit()
        return {"success": True, "valid_fix": False, "gps_status": loc.gps_status}

    if not validate_coordinates(payload.latitude, payload.longitude):
        loc.gps_status = "INVALID"
        db.commit()
        raise HTTPException(status_code=422, detail="Invalid GPS coordinates supplied.")

    geo = reverse_geocode(payload.latitude, payload.longitude)
    loc.session_id = payload.session_id
    loc.latitude = payload.latitude
    loc.longitude = payload.longitude
    loc.accuracy_meters = payload.accuracy_meters
    loc.heading_deg = payload.heading_deg
    loc.speed_mps = payload.speed_mps
    loc.address = geo["address"]
    loc.gps_status = "ACTIVE"
    loc.tracking_active = True

    db.add(
        LocationHistory(
            user_id=current_user.id,
            session_id=payload.session_id,
            latitude=payload.latitude,
            longitude=payload.longitude,
            accuracy_meters=payload.accuracy_meters,
            heading_deg=payload.heading_deg,
            address=geo["address"],
        )
    )
    db.commit()
    db.refresh(loc)

    return {
        "success": True,
        "valid_fix": True,
        "location": {
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "accuracy_meters": loc.accuracy_meters,
            "heading_deg": loc.heading_deg,
            "speed_mps": loc.speed_mps,
            "address": loc.address,
            "gps_status": loc.gps_status,
            "tracking_active": loc.tracking_active,
            "maps_link": google_maps_pin_url(loc.latitude, loc.longitude),
            "updated_at": loc.updated_at,
        },
    }


@router.get("/api/location/current")
def get_current_location(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()
    if not loc:
        return {
            "tracking_active": False,
            "gps_status": "INACTIVE",
            "location": None,
        }
    has_fix = validate_coordinates(loc.latitude, loc.longitude)
    return {
        "tracking_active": loc.tracking_active,
        "gps_status": loc.gps_status,
        "location": {
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "accuracy_meters": loc.accuracy_meters,
            "heading_deg": loc.heading_deg,
            "speed_mps": loc.speed_mps,
            "address": loc.address,
            "maps_link": google_maps_pin_url(loc.latitude, loc.longitude) if has_fix else None,
            "updated_at": loc.updated_at,
        }
        if has_fix
        else None,
    }


def _resolve_lat_lng(
    lat: Optional[float], lng: Optional[float], current_user: User, db: Session
) -> tuple[float, float]:
    if validate_coordinates(lat, lng):
        return float(lat), float(lng)
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()
    if loc and validate_coordinates(loc.latitude, loc.longitude):
        return float(loc.latitude), float(loc.longitude)
    raise HTTPException(
        status_code=400,
        detail="Valid GPS location unavailable. Enable GPS location tracking or provide coordinates.",
    )


def _search_and_cache_places(
    category: str,
    lat: Optional[float],
    lng: Optional[float],
    radius: int,
    current_user: User,
    db: Session,
) -> dict:
    use_lat, use_lng = _resolve_lat_lng(lat, lng, current_user, db)
    res = search_nearby_places(use_lat, use_lng, category=category, radius_meters=radius)
    if res["places"]:
        for item in res["places"][:8]:
            db.add(NearbyPlace(user_id=current_user.id, **item))
        db.commit()
    return {"origin": {"latitude": use_lat, "longitude": use_lng}, **res}


@router.get("/api/places/parking")
def get_nearby_parking(
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius: int = Query(5000, ge=500, le=25000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _search_and_cache_places("PARKING", lat, lng, radius, current_user, db)


@router.get("/api/places/petrol-stations")
def get_nearby_petrol_stations(
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius: int = Query(5000, ge=500, le=25000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _search_and_cache_places("PETROL", lat, lng, radius, current_user, db)


@router.get("/api/places/hospitals")
def get_nearby_hospitals(
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius: int = Query(8000, ge=500, le=35000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _search_and_cache_places("HOSPITAL", lat, lng, radius, current_user, db)


@router.post("/api/places/route")
def calculate_route_endpoint(
    payload: RouteQueryRequest,
    current_user: User = Depends(get_current_user),
):
    return compute_route(payload.origin_lat, payload.origin_lng, payload.dest_lat, payload.dest_lng)


@router.post("/api/emergency/trigger")
def trigger_emergency_endpoint(
    payload: EmergencyTriggerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return trigger_emergency_response(
        db=db,
        user=current_user,
        session_id=payload.session_id,
        eye_closure_duration=payload.eye_closure_duration,
        trigger_source=payload.trigger_source,
        mode=payload.mode,
    )


@router.get("/api/emergency/status")
def get_emergency_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest_event = (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.user_id == current_user.id)
        .order_by(EmergencyEvent.created_at.desc())
        .first()
    )
    vs = get_or_create_vehicle_status(db, current_user.id)
    loc = db.query(DriverLocation).filter(DriverLocation.user_id == current_user.id).first()

    notifs = []
    logs = []
    parking_recs = []
    if latest_event:
        notifs = (
            db.query(EmergencyNotification)
            .filter(EmergencyNotification.event_id == latest_event.id)
            .order_by(EmergencyNotification.created_at.desc())
            .all()
        )
        logs = (
            db.query(EmergencyResponseLog)
            .filter(EmergencyResponseLog.event_id == latest_event.id)
            .order_by(EmergencyResponseLog.created_at.asc())
            .all()
        )
        parking_recs = (
            db.query(ParkingRecommendation)
            .filter(ParkingRecommendation.event_id == latest_event.id)
            .all()
        )

    db.commit()
    return {
        "active_emergency": {
            "id": latest_event.id,
            "event_code": latest_event.event_code,
            "trigger_source": latest_event.trigger_source,
            "eye_closure_duration": latest_event.eye_closure_duration,
            "latitude": latest_event.latitude,
            "longitude": latest_event.longitude,
            "address": latest_event.address,
            "response_status": latest_event.response_status,
            "recommended_parking_name": latest_event.recommended_parking_name,
            "recommended_hospital_name": latest_event.recommended_hospital_name,
            "is_acknowledged": latest_event.is_acknowledged,
            "created_at": latest_event.created_at,
        }
        if latest_event
        else None,
        "vehicle_status": {
            "vehicle_connected": vs.vehicle_connected,
            "integration_mode": vs.integration_mode,
            "hazard_status": vs.hazard_status,
            "parking_assist_status": vs.parking_assist_status,
        },
        "gps": {
            "tracking_active": loc.tracking_active if loc else False,
            "gps_status": loc.gps_status if loc else "INACTIVE",
            "latitude": loc.latitude if loc else None,
            "longitude": loc.longitude if loc else None,
            "address": loc.address if loc else None,
        },
        "notifications": [
            {
                "id": n.id,
                "channel": n.channel,
                "recipient": n.recipient,
                "delivery_status": n.delivery_status,
                "provider_response": n.provider_response,
                "retry_count": n.retry_count,
                "created_at": n.created_at,
                "sent_at": n.sent_at,
            }
            for n in notifs
        ],
        "parking_recommendations": [
            {
                "id": p.id,
                "place_name": p.place_name,
                "address": p.address,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "distance_meters": p.distance_meters,
                "travel_time_seconds": p.travel_time_seconds,
                "mode": p.mode,
                "status": p.status,
            }
            for p in parking_recs
        ],
        "logs": [
            {
                "id": lg.id,
                "step_name": lg.step_name,
                "status": lg.status,
                "details": lg.details,
                "created_at": lg.created_at,
            }
            for lg in logs
        ],
    }


@router.post("/api/emergency/acknowledge")
def acknowledge_emergency_event(
    payload: EmergencyAcknowledgeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.id == payload.event_id, EmergencyEvent.user_id == current_user.id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Emergency event not found")
    ev.is_acknowledged = True
    ev.response_status = "ACKNOWLEDGED"
    ev.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"success": True, "event_id": ev.id, "response_status": ev.response_status}


@router.post("/api/emergency/notify-contacts")
def notify_emergency_contacts_endpoint(
    payload: NotifyContactsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.retry_notification_id:
        n = (
            db.query(EmergencyNotification)
            .filter(
                EmergencyNotification.id == payload.retry_notification_id,
                EmergencyNotification.user_id == current_user.id,
            )
            .first()
        )
        if not n:
            raise HTTPException(status_code=404, detail="Notification record not found")
        updated = retry_notification(db, n)
        return {
            "retried": True,
            "notification": {
                "id": updated.id,
                "channel": updated.channel,
                "delivery_status": updated.delivery_status,
                "provider_response": updated.provider_response,
                "retry_count": updated.retry_count,
            },
        }

    if payload.event_id:
        ev = (
            db.query(EmergencyEvent)
            .filter(EmergencyEvent.id == payload.event_id, EmergencyEvent.user_id == current_user.id)
            .first()
        )
    else:
        ev = (
            db.query(EmergencyEvent)
            .filter(EmergencyEvent.user_id == current_user.id)
            .order_by(EmergencyEvent.created_at.desc())
            .first()
        )
    if not ev:
        raise HTTPException(status_code=404, detail="No emergency event found to notify contacts for")

    sent = dispatch_emergency_notifications(db=db, user=current_user, event=ev)
    return {
        "event_id": ev.id,
        "notifications_created": len(sent),
        "notifications": [
            {
                "id": n.id,
                "channel": n.channel,
                "recipient": n.recipient,
                "delivery_status": n.delivery_status,
                "provider_response": n.provider_response,
            }
            for n in sent
        ],
    }


@router.get("/api/emergency/history")
def get_emergency_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    events = (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.user_id == current_user.id)
        .order_by(EmergencyEvent.created_at.desc())
        .limit(50)
        .all()
    )
    hazards = (
        db.query(HazardEvent)
        .filter(HazardEvent.user_id == current_user.id)
        .order_by(HazardEvent.created_at.desc())
        .limit(30)
        .all()
    )
    return {
        "events": [
            {
                "id": e.id,
                "event_code": e.event_code,
                "trigger_source": e.trigger_source,
                "eye_closure_duration": e.eye_closure_duration,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "address": e.address,
                "response_status": e.response_status,
                "recommended_parking_name": e.recommended_parking_name,
                "recommended_hospital_name": e.recommended_hospital_name,
                "is_acknowledged": e.is_acknowledged,
                "created_at": e.created_at,
            }
            for e in events
        ],
        "hazard_events": [
            {
                "id": h.id,
                "requested_state": h.requested_state,
                "confirmed_state": h.confirmed_state,
                "mode": h.mode,
                "status_message": h.status_message,
                "created_at": h.created_at,
            }
            for h in hazards
        ],
    }


@router.get("/api/emergency/contacts")
def list_emergency_contacts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    contacts = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id, EmergencyContact.is_active == True)
        .order_by(EmergencyContact.created_at.desc())
        .all()
    )
    return {
        "contacts": [
            {
                "id": c.id,
                "contact_name": c.contact_name,
                "mobile_number": c.mobile_number,
                "email": c.email,
                "relationship_label": c.relationship_label,
                "notification_preference": c.notification_preference,
                "consent_granted": c.consent_granted,
                "created_at": c.created_at,
            }
            for c in contacts
        ]
    }


@router.post("/api/emergency/contacts")
def create_emergency_contact(
    payload: EmergencyContactCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = EmergencyContact(
        user_id=current_user.id,
        contact_name=payload.contact_name.strip(),
        mobile_number=payload.mobile_number.strip(),
        email=payload.email.lower(),
        relationship_label=payload.relationship_label.strip(),
        notification_preference=payload.notification_preference,
        consent_granted=payload.consent_granted,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return {
        "success": True,
        "contact": {
            "id": contact.id,
            "contact_name": contact.contact_name,
            "mobile_number": contact.mobile_number,
            "email": contact.email,
            "relationship_label": contact.relationship_label,
            "notification_preference": contact.notification_preference,
            "consent_granted": contact.consent_granted,
        },
    }


@router.delete("/api/emergency/contacts/{contact_id}")
def delete_emergency_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.id == contact_id, EmergencyContact.user_id == current_user.id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    db.delete(c)
    db.commit()
    return {"success": True}


@router.post("/api/vehicle/hazard-request")
def vehicle_hazard_request(
    payload: HazardRequestPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return request_hazard_lights(
        db=db,
        user=current_user,
        requested_state=payload.requested_state,
        mode=payload.mode,
        session_id=payload.session_id,
        event_id=payload.event_id,
    )


@router.post("/api/vehicle/parking-assistance")
def vehicle_parking_assistance(
    payload: ParkingAssistanceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vs = get_or_create_vehicle_status(db, current_user.id)
    if payload.mode == "MODE_B_VEHICLE":
        if not vs.vehicle_connected:
            vs.integration_mode = "MODE_B_VEHICLE"
            vs.parking_assist_status = "VEHICLE_UNAVAILABLE"
            db.commit()
            return {
                "mode": "MODE_B_VEHICLE",
                "is_simulated": False,
                "vehicle_connected": False,
                "status": "VEHICLE_UNAVAILABLE",
                "message": "Compatible authorized vehicle control interface is unavailable. Vehicle was NOT steered or parked.",
            }
        vs.parking_assist_status = "AUTHORIZED_INTERFACE_REQUESTED"
        db.commit()
        return {
            "mode": "MODE_B_VEHICLE",
            "is_simulated": False,
            "vehicle_connected": True,
            "status": vs.parking_assist_status,
            "message": "Safe pullover request transmitted to connected vehicle interface.",
        }

    vs.integration_mode = "MODE_A_SIMULATED"
    vs.parking_assist_status = "SIMULATED_PARKING_SEQUENCE_ACTIVE"
    if payload.place_name and validate_coordinates(payload.latitude, payload.longitude):
        db.add(
            ParkingRecommendation(
                event_id=payload.event_id,
                user_id=current_user.id,
                place_name=payload.place_name,
                address=payload.address or "Selected parking destination",
                latitude=payload.latitude,
                longitude=payload.longitude,
                mode="MODE_A_SIMULATED",
                status="SIMULATED_SEQUENCE_ACTIVE",
            )
        )
    db.commit()
    return {
        "mode": "MODE_A_SIMULATED",
        "is_simulated": True,
        "vehicle_connected": False,
        "status": "SIMULATED_PARKING_SEQUENCE_ACTIVE",
        "sequence_steps": [
            "[SIMULATED] Route guidance locked to recommended safe parking zone",
            "[SIMULATED] Smart hazard flashers requested",
            "[SIMULATED] Speed reduction & safe shoulder pullover advisory displayed",
        ],
        "message": "SIMULATED DEMONSTRATION ONLY: Displaying automated safe parking sequence (no physical vehicle control).",
    }


@router.get("/api/vehicle/status")
def get_vehicle_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    vs = get_or_create_vehicle_status(db, current_user.id)
    db.commit()
    return {
        "vehicle_connected": vs.vehicle_connected,
        "integration_mode": vs.integration_mode,
        "hazard_status": vs.hazard_status,
        "parking_assist_status": vs.parking_assist_status,
        "speed_kph": vs.speed_kph,
        "last_confirmed_at": vs.last_confirmed_at,
    }


@router.websocket("/ws/emergency-status")
async def ws_emergency_status(websocket: WebSocket, token: str = Query(...)):
    db = SessionLocal()
    try:
        user = get_user_from_token_str(token, db)
        if not user:
            await websocket.close(code=4001, reason="Unauthorized")
            return

        await websocket.accept()
        _emergency_ws_clients.setdefault(user.id, []).append(websocket)

        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
            elif msg.get("type") == "status_request":
                vs = get_or_create_vehicle_status(db, user.id)
                loc = db.query(DriverLocation).filter(DriverLocation.user_id == user.id).first()
                ev = (
                    db.query(EmergencyEvent)
                    .filter(EmergencyEvent.user_id == user.id)
                    .order_by(EmergencyEvent.created_at.desc())
                    .first()
                )
                await websocket.send_json(
                    {
                        "type": "emergency_status",
                        "gps_status": loc.gps_status if loc else "INACTIVE",
                        "latitude": loc.latitude if loc else None,
                        "longitude": loc.longitude if loc else None,
                        "hazard_status": vs.hazard_status,
                        "vehicle_connected": vs.vehicle_connected,
                        "active_event_code": ev.event_code if ev else None,
                        "response_status": ev.response_status if ev else "NORMAL",
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        if user := locals().get("user"):
            conns = _emergency_ws_clients.get(user.id, [])
            if websocket in conns:
                conns.remove(websocket)
        db.close()
