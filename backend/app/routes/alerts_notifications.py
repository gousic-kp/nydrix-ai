"""Adaptive Safety Alerts and Notification Centre routes."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import Alert, Notification, User

router = APIRouter(prefix="/api/v1", tags=["Alerts & Notifications"])


@router.get("/alerts")
def list_alerts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alerts = (
        db.query(Alert)
        .filter(Alert.user_id == current_user.id)
        .order_by(Alert.created_at.desc())
        .limit(100)
        .all()
    )
    return {
        "alerts": [
            {
                "id": a.id,
                "session_id": a.session_id,
                "level": a.level,
                "category": a.category,
                "title": a.title,
                "message": a.message,
                "explanation": a.explanation,
                "is_acknowledged": a.is_acknowledged,
                "is_resolved": a.is_resolved,
                "acknowledged_at": a.acknowledged_at,
                "resolved_at": a.resolved_at,
                "created_at": a.created_at,
            }
            for a in alerts
        ]
    }


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == current_user.id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_acknowledged = True
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"success": True, "id": alert.id, "is_acknowledged": True}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == current_user.id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    now = datetime.now(timezone.utc)
    alert.is_acknowledged = True
    alert.is_resolved = True
    alert.acknowledged_at = alert.acknowledged_at or now
    alert.resolved_at = now
    db.commit()
    return {"success": True, "id": alert.id, "is_resolved": True}


@router.get("/notifications")
def list_notifications(
    category: str | None = None,
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Notification).filter(Notification.user_id == current_user.id)
    if category:
        q = q.filter(Notification.category == category)
    if unread_only:
        q = q.filter(Notification.is_read == False)
    items = q.order_by(Notification.created_at.desc()).limit(100).all()
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)
        .count()
    )
    return {
        "unread_count": unread_count,
        "notifications": [
            {
                "id": n.id,
                "category": n.category,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "is_acknowledged": n.is_acknowledged,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    n.is_acknowledged = True
    db.commit()
    return {"success": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id).update(
        {"is_read": True, "is_acknowledged": True}
    )
    db.commit()
    return {"success": True}


@router.delete("/notifications/clear")
def clear_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id).delete()
    db.commit()
    return {"success": True}
