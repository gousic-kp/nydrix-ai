"""Personal Cognitive Baseline calibration and retrieval routes."""

from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.baseline_engine import CALIBRATION_DISCLAIMER, compute_calibration_summary
from app.core.deps import get_current_user
from app.cv.face_landmarker import decode_base64_frame, get_vision_analyzer
from app.db.database import get_db
from app.db.models import DriverBaseline, Notification, User
from app.schemas.monitoring import CalibrationSaveRequest
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/v1/baseline", tags=["Personal Baseline"])


class CalibrationFrameBatchRequest(BaseModel):
    frames_base64: List[str]
    notes: str | None = None


@router.get("")
def get_active_baseline(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    active = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == current_user.id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )
    history = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == current_user.id)
        .order_by(DriverBaseline.calibrated_at.desc())
        .limit(5)
        .all()
    )
    return {
        "active": {
            "id": active.id,
            "status": active.status,
            "calibration_quality": active.calibration_quality,
            "sample_count": active.sample_count,
            "baseline_ear": active.baseline_ear,
            "baseline_blink_rate": active.baseline_blink_rate,
            "baseline_head_movement": active.baseline_head_movement,
            "baseline_gaze_variance": active.baseline_gaze_variance,
            "baseline_facial_movement": active.baseline_facial_movement,
            "notes": active.notes,
            "calibrated_at": active.calibrated_at,
        }
        if active
        else None,
        "history_count": len(history),
        "disclaimer": CALIBRATION_DISCLAIMER,
    }


@router.post("/save")
def save_baseline(
    payload: CalibrationSaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(DriverBaseline).filter(DriverBaseline.user_id == current_user.id).update({"is_active": False})
    baseline = DriverBaseline(
        user_id=current_user.id,
        is_active=True,
        status="CALIBRATED",
        calibration_quality=payload.calibration_quality,
        sample_count=payload.sample_count,
        baseline_ear=payload.baseline_ear,
        baseline_blink_rate=payload.baseline_blink_rate,
        baseline_head_movement=payload.baseline_head_movement,
        baseline_gaze_variance=payload.baseline_gaze_variance,
        baseline_facial_movement=payload.baseline_facial_movement,
        notes=payload.notes or "Personal webcam baseline calibration.",
        calibrated_at=datetime.now(timezone.utc),
    )
    db.add(baseline)
    db.add(
        Notification(
            user_id=current_user.id,
            category="calibration",
            severity="INFO",
            title="Personal Baseline Calibrated",
            message=f"Saved baseline from {payload.sample_count} reliable observations (quality {int(payload.calibration_quality * 100)}%).",
        )
    )
    db.commit()
    db.refresh(baseline)
    record_audit_log(db, action="BASELINE_CALIBRATED", resource_type="driver_baseline", user_id=current_user.id, resource_id=str(baseline.id))
    return {"success": True, "baseline_id": baseline.id, "disclaimer": CALIBRATION_DISCLAIMER}


@router.post("/calibrate-frames")
def calibrate_from_frames(
    payload: CalibrationFrameBatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if len(payload.frames_base64) < 5:
        raise HTTPException(status_code=400, detail="Provide at least 5 webcam frames for calibration.")

    analyzer = get_vision_analyzer()
    observations = []
    for idx, b64 in enumerate(payload.frames_base64[:60]):
        frame = decode_base64_frame(b64)
        obs = analyzer.analyze_frame(frame, timestamp_ms=idx * 150)
        observations.append(obs.to_dict())

    try:
        summary = compute_calibration_summary(observations)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    db.query(DriverBaseline).filter(DriverBaseline.user_id == current_user.id).update({"is_active": False})
    baseline = DriverBaseline(
        user_id=current_user.id,
        is_active=True,
        status="CALIBRATED",
        calibration_quality=summary["calibration_quality"],
        sample_count=summary["sample_count"],
        baseline_ear=summary["baseline_ear"],
        baseline_blink_rate=summary["baseline_blink_rate"],
        baseline_head_movement=summary["baseline_head_movement"],
        baseline_gaze_variance=summary["baseline_gaze_variance"],
        baseline_facial_movement=summary["baseline_facial_movement"],
        notes=payload.notes or "Live MediaPipe FaceLandmarker personal calibration.",
        calibrated_at=datetime.now(timezone.utc),
    )
    db.add(baseline)
    db.add(
        Notification(
            user_id=current_user.id,
            category="calibration",
            severity="INFO",
            title="Baseline Recalibration Completed",
            message=f"Captured {summary['sample_count']} reliable face frames (quality {int(summary['calibration_quality'] * 100)}%).",
        )
    )
    db.commit()
    db.refresh(baseline)
    return {"success": True, "baseline": summary, "baseline_id": baseline.id}
