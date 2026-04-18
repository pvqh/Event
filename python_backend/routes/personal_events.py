from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import List

from python_backend.database import get_db
from python_backend.models import PersonalEvent, PersonalEventOut, PersonalEventCreate
from python_backend.auth_utils import require_user

router = APIRouter(prefix="/api/personal-events", tags=["personal-events"])


@router.get("", response_model=List[PersonalEventOut])
def list_personal_events(request: Request, db: Session = Depends(get_db)):
    user_id = require_user(request)
    events = (
        db.query(PersonalEvent)
        .filter(PersonalEvent.user_id == user_id)
        .order_by(PersonalEvent.start_time.asc())
        .all()
    )
    return [PersonalEventOut.from_orm_personal(e) for e in events]


@router.post("", response_model=PersonalEventOut, status_code=201)
def create_personal_event(
    data: PersonalEventCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    event = PersonalEvent(
        user_id=user_id,
        title=data.title,
        description=data.description,
        start_time=data.startTime,
        end_time=data.endTime,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return PersonalEventOut.from_orm_personal(event)


@router.delete("/{event_id}", status_code=204)
def delete_personal_event(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    event = (
        db.query(PersonalEvent)
        .filter(PersonalEvent.id == event_id, PersonalEvent.user_id == user_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=404, detail="Personal event not found")

    db.delete(event)
    db.commit()
