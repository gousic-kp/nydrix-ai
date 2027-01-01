"""Dataset overview, CSV upload/export, and ML model training/evaluation endpoints."""

import io
from typing import Any, Dict, List
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.dataset_engine import CLASSES, FEATURE_COLUMNS, get_dataset_engine
from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import AttentionMetric, CognitiveMetric, MonitoringSession, User

router = APIRouter(prefix="/api/v1/dataset", tags=["Dataset & ML Model"])


class DatasetAppendRequest(BaseModel):
    rows: List[Dict[str, Any]]


@router.get("/overview")
def dataset_overview(current_user: User = Depends(get_current_user)):
    return get_dataset_engine().overview(preview_limit=30)


@router.get("/export")
def export_dataset_csv(current_user: User = Depends(get_current_user)):
    engine = get_dataset_engine()
    df = engine.load_dataframe()
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="nydrix_driver_cognitive_dataset.csv"'},
    )


@router.post("/train")
def retrain_model(
    include_live_sessions: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    engine = get_dataset_engine()
    df = engine.load_dataframe()

    added_live = 0
    if include_live_sessions:
        live_sessions = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.user_id == current_user.id, MonitoringSession.is_simulated == False)
            .all()
        )
        live_ids = [s.id for s in live_sessions]
        if live_ids:
            cogs = db.query(CognitiveMetric).filter(CognitiveMetric.session_id.in_(live_ids)).all()
            atts = db.query(AttentionMetric).filter(AttentionMetric.session_id.in_(live_ids)).all()
            live_rows = []
            for idx, c in enumerate(cogs):
                if c.classification not in CLASSES:
                    continue
                att_score = atts[idx].attention_score if idx < len(atts) else 80.0
                live_rows.append(
                    {
                        "sample_id": f"LIVE-{c.id}",
                        "scenario": "Live Webcam Session",
                        "blink_frequency_bpm": c.blink_frequency,
                        "mean_ear": 0.28,
                        "eye_closure_ratio": c.eye_closure_ratio,
                        "eye_closure_duration_ms": c.eye_closure_ratio * 1000.0,
                        "gaze_change_rate": c.gaze_change_rate,
                        "gaze_variance": 0.08,
                        "head_movement_rate": c.head_movement_rate,
                        "facial_movement_index": c.facial_movement_index,
                        "attention_consistency": att_score,
                        "environmental_complexity": c.environmental_complexity,
                        "session_duration_min": 10.0,
                        "workload_score": c.workload_score,
                        "workload_label": c.classification,
                        "fatigue_label": "NORMAL",
                        "data_origin": "LIVE_WEBCAM",
                    }
                )
            if live_rows:
                df = pd.concat([df, pd.DataFrame(live_rows)], ignore_index=True)
                added_live = len(live_rows)

    evaluation = engine.train_from_dataframe(df)
    return {"success": True, "live_rows_included": added_live, "evaluation": evaluation}


@router.post("/append")
def append_dataset_rows(
    payload: DatasetAppendRequest,
    current_user: User = Depends(get_current_user),
):
    try:
        return get_dataset_engine().append_rows(payload.rows)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/upload-csv")
async def upload_dataset_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    raw = await file.read()
    try:
        uploaded_df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {exc}")

    missing = [col for col in FEATURE_COLUMNS + ["workload_label"] if col not in uploaded_df.columns]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required CSV columns: {', '.join(missing)}")

    rows = uploaded_df.to_dict(orient="records")
    try:
        return get_dataset_engine().append_rows(rows)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
