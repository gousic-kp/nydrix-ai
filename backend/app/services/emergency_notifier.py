"""Authorized SMS (Twilio) and Email (SMTP) Emergency Contact Notification Engine."""

from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import EmergencyContact, EmergencyEvent, EmergencyNotification, User
from app.services.maps_places_service import google_maps_pin_url, validate_coordinates


def build_sms_body(
    driver_name: str,
    gps_location: str,
    maps_link: str,
    nearby_parking: str,
) -> str:
    return (
        "NYDRIX AI EMERGENCY ALERT\n\n"
        "A critical prolonged eye-closure event has been detected during a driver monitoring session.\n\n"
        f"Driver: {driver_name}\n\n"
        f"Current Location: {gps_location}\n\n"
        f"Map Location: {maps_link}\n\n"
        f"Nearby Safe Parking: {nearby_parking}\n\n"
        "Please contact the driver immediately and arrange appropriate assistance.\n\n"
        "This message was generated automatically by NYDRIX AI."
    )


def build_email_body(
    driver_name: str,
    gps_address: str,
    maps_link: str,
    nearby_hospital: str,
    nearby_parking: str,
) -> str:
    return (
        "Dear Emergency Contact,\n\n"
        "NYDRIX AI has detected a critical prolonged eye-closure event during an active driver monitoring session.\n\n"
        f"Driver Information:\n{driver_name}\n\n"
        f"Current Location:\n{gps_address}\n\n"
        f"Google Maps Location:\n{maps_link}\n\n"
        f"Nearby Hospital:\n{nearby_hospital}\n\n"
        f"Suggested Safe Parking:\n{nearby_parking}\n\n"
        "Please attempt to contact the driver and arrange appropriate assistance.\n\n"
        "This is an automated safety notification. The system has detected an abnormal eye-monitoring event "
        "and cannot independently confirm a medical emergency.\n\n"
        "NYDRIX AI Emergency Response System."
    )


def _send_sms_via_twilio(to_number: str, body: str) -> tuple[str, str]:
    settings = get_settings()
    sid = settings.twilio_account_sid.strip()
    token = settings.twilio_auth_token.strip()
    from_num = settings.twilio_from_number.strip()
    if not (sid and token and from_num):
        return "NOT_CONFIGURED", "SMS provider credentials (TWILIO_ACCOUNT_SID/AUTH_TOKEN/FROM_NUMBER) not configured."

    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, token),
                data={"From": from_num, "To": to_number, "Body": body},
            )
            if 200 <= res.status_code < 300:
                msg_sid = res.json().get("sid", "confirmed")
                return "SENT", f"Twilio accepted message ({msg_sid})"
            return "FAILED", f"Twilio HTTP {res.status_code}: {res.text[:160]}"
    except Exception as exc:
        return "FAILED", f"SMS delivery error: {exc}"


def _send_email_via_smtp(to_email: str, subject: str, body: str) -> tuple[str, str]:
    settings = get_settings()
    host = settings.smtp_host.strip()
    user = settings.smtp_user.strip()
    pw = settings.smtp_password.strip()
    sender = (settings.smtp_from_email or user).strip()
    if not (host and user and pw and sender):
        return "NOT_CONFIGURED", "Email service (SMTP_HOST/USER/PASSWORD) not configured."

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(host, settings.smtp_port, timeout=8.0) as server:
            server.starttls()
            server.login(user, pw)
            server.send_message(msg)
        return "SENT", "SMTP server accepted message for delivery"
    except Exception as exc:
        return "FAILED", f"Email delivery error: {exc}"


def dispatch_emergency_notifications(
    db: Session,
    user: User,
    event: EmergencyEvent,
    nearby_parking_label: Optional[str] = None,
    nearby_hospital_label: Optional[str] = None,
) -> List[EmergencyNotification]:
    """
    Notify explicitly consented saved EmergencyContacts for the given EmergencyEvent.
    Prevents duplicate notifications per (event_id, contact_id, channel) and never fabricates delivery confirmation.
    """
    contacts = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.user_id == user.id,
            EmergencyContact.is_active == True,
            EmergencyContact.consent_granted == True,
        )
        .all()
    )

    if validate_coordinates(event.latitude, event.longitude):
        gps_str = f"{event.latitude:.5f}, {event.longitude:.5f}"
        gps_addr = event.address or gps_str
        maps_link = google_maps_pin_url(event.latitude, event.longitude)
    else:
        gps_str = "GPS location unavailable"
        gps_addr = "GPS location unavailable"
        maps_link = "Unavailable (GPS fix missing)"

    parking_text = nearby_parking_label or event.recommended_parking_name or "Unavailable (check Emergency Response Centre)"
    hospital_text = nearby_hospital_label or event.recommended_hospital_name or "Unavailable (check local emergency services)"

    created: List[EmergencyNotification] = []

    for contact in contacts:
        channels: List[str] = []
        if contact.notification_preference in ("SMS_AND_EMAIL", "SMS_ONLY") and contact.mobile_number:
            channels.append("SMS")
        if contact.notification_preference in ("SMS_AND_EMAIL", "EMAIL_ONLY") and contact.email:
            channels.append("EMAIL")

        for ch in channels:
            existing = (
                db.query(EmergencyNotification)
                .filter(
                    EmergencyNotification.event_id == event.id,
                    EmergencyNotification.contact_id == contact.id,
                    EmergencyNotification.channel == ch,
                )
                .first()
            )
            if existing:
                continue

            if ch == "SMS":
                body = build_sms_body(user.full_name, gps_str, maps_link, parking_text)
                status, resp_msg = _send_sms_via_twilio(contact.mobile_number, body)
                notif = EmergencyNotification(
                    event_id=event.id,
                    user_id=user.id,
                    contact_id=contact.id,
                    channel="SMS",
                    recipient=contact.mobile_number,
                    subject=None,
                    body=body,
                    delivery_status=status,
                    provider_response=resp_msg,
                    sent_at=datetime.now(timezone.utc) if status == "SENT" else None,
                )
            else:
                subject = "URGENT: NYDRIX AI Driver Safety Emergency Alert"
                body = build_email_body(user.full_name, gps_addr, maps_link, hospital_text, parking_text)
                status, resp_msg = _send_email_via_smtp(contact.email, subject, body)
                notif = EmergencyNotification(
                    event_id=event.id,
                    user_id=user.id,
                    contact_id=contact.id,
                    channel="EMAIL",
                    recipient=contact.email,
                    subject=subject,
                    body=body,
                    delivery_status=status,
                    provider_response=resp_msg,
                    sent_at=datetime.now(timezone.utc) if status == "SENT" else None,
                )

            db.add(notif)
            created.append(notif)

    db.commit()
    for n in created:
        db.refresh(n)
    return created


def retry_notification(db: Session, notif: EmergencyNotification, max_retries: int = 3) -> EmergencyNotification:
    if notif.delivery_status == "SENT":
        return notif
    if notif.retry_count >= max_retries:
        notif.provider_response = f"Retry limit reached ({max_retries}). {notif.provider_response or ''}".strip()
        db.commit()
        return notif

    notif.retry_count += 1
    if notif.channel == "SMS":
        status, resp_msg = _send_sms_via_twilio(notif.recipient, notif.body)
    else:
        status, resp_msg = _send_email_via_smtp(
            notif.recipient,
            notif.subject or "URGENT: NYDRIX AI Driver Safety Emergency Alert",
            notif.body,
        )
    notif.delivery_status = status
    notif.provider_response = resp_msg
    if status == "SENT":
        notif.sent_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(notif)
    return notif
