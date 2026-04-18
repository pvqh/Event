from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

from python_backend.database import get_db
from python_backend.models import UserInteraction, InteractionCreate
from python_backend.auth_utils import get_optional_user

router = APIRouter(prefix="/api/interactions", tags=["interactions"])

ACTION_WEIGHTS = {
    "click": 0.5,
    "view": 0.3,
    "search": 0.2,
}


@router.post("", status_code=204)
def record_interaction(
    data: InteractionCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_optional_user(request)
    if not user_id:
        return

    if data.action not in ACTION_WEIGHTS:
        raise HTTPException(status_code=400, detail=f"Unknown action: {data.action}")

    interaction = UserInteraction(
        user_id=user_id,
        action=data.action,
        event_id=data.eventId,
        query=data.query,
        weight=ACTION_WEIGHTS[data.action],
    )
    db.add(interaction)
    db.commit()
