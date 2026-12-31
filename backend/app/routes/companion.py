"""NYDRIX Intelligence AI Companion API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.companion_engine import SUGGESTED_QUESTIONS, answer_companion_query
from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.schemas.monitoring import CompanionQueryRequest

router = APIRouter(prefix="/api/v1/companion", tags=["AI Companion"])


@router.get("/suggestions")
def get_suggestions(current_user: User = Depends(get_current_user)):
    return {"suggestions": SUGGESTED_QUESTIONS}


@router.post("/ask")
def ask_companion(
    payload: CompanionQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return answer_companion_query(
        db=db,
        user=current_user,
        question=payload.question,
        session_id=payload.session_id,
    )
