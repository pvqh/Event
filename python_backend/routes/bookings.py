from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload
from typing import List

from python_backend.database import get_db
from python_backend.models import Booking, Event, BookingOut, BookingCreate
from python_backend.auth_utils import require_user

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.get("", response_model=List[BookingOut])
def list_bookings(request: Request, db: Session = Depends(get_db)):
    user_id = require_user(request)
    bookings = (
        db.query(Booking)
        .options(joinedload(Booking.event))
        .filter(Booking.user_id == user_id)
        .all()
    )
    return [BookingOut.from_orm_booking(b) for b in bookings]


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(
    data: BookingCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    event = db.query(Event).filter(Event.id == data.eventId).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    existing = (
        db.query(Booking)
        .filter(
            Booking.user_id == user_id,
            Booking.event_id == data.eventId,
            Booking.status == "confirmed",
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Already booked this event")

    booking = Booking(user_id=user_id, event_id=data.eventId, status="confirmed")
    db.add(booking)
    db.commit()
    db.refresh(booking)

    booking = (
        db.query(Booking)
        .options(joinedload(Booking.event))
        .filter(Booking.id == booking.id)
        .first()
    )
    return BookingOut.from_orm_booking(booking)


@router.patch("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    booking = (
        db.query(Booking)
        .options(joinedload(Booking.event))
        .filter(Booking.id == booking_id, Booking.user_id == user_id)
        .first()
    )
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = "cancelled"
    db.commit()
    db.refresh(booking)
    return BookingOut.from_orm_booking(booking)
