from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_, case, func
from typing import Optional, List
from datetime import datetime

from python_backend.database import get_db
from python_backend.models import (
    Event,
    Booking,
    UserInteraction,
    EventOut,
    EventCreate,
    RecommendedEventOut,
    RecommendRequest,
)
from python_backend.recommender import recommend_events
from python_backend.embeddings import get_cache, add_to_cache, remove_from_cache
from python_backend.auth_utils import get_optional_user, require_user

router = APIRouter(prefix="/api/events", tags=["events"])

VALID_CATEGORIES = [
    "Concerts", "Exhibitions", "Festivals", "Theater", "Movies",
    "Education", "Kids", "Parties", "Sports", "Tours", "Quests",
    "Business", "Entertainment", "Charity", "Recreation", "Fashion",
    "Photography", "Shopping", "Fair", "Promotions", "Other",
]


@router.get("", response_model=List[EventOut])
def list_events(
    request: Request,
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    mine: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    date_from: Optional[str] = Query(None, description="ISO date, e.g. 2026-05-01"),
    date_to:   Optional[str] = Query(None, description="ISO date, e.g. 2026-12-31"),
    city:      Optional[str] = Query(None, description="Partial city/location name"),
    db: Session = Depends(get_db),
):
    """
    HOW SEARCH WORKS
    ----------------
    Searches across title, location, category AND description so
    that "Moscow" finds events in Moscow, "jazz" finds jazz concerts,
    "outdoor" finds events whose description mentions outdoors, etc.

    Relevance tiers (highest first):
      100 — exact title match
       50 — title starts with search term
       20 — title contains search term
       10 — location contains search term
        5 — description contains search term
        2 — category matches

    FILTERS
    -------
    date_from / date_to  — ISO date strings (inclusive)
    city                 — partial match against the location field
    category             — exact match against the category field
    """
    query = db.query(Event)

    if mine:
        user_id = require_user(request)
        query = query.filter(Event.created_by == user_id)

    if category:
        query = query.filter(Event.category == category)

    # ── Date range filter ──────────────────────────────────────────────────
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            query = query.filter(Event.start_time >= dt_from)
        except ValueError:
            pass

    if date_to:
        try:
            # end of the chosen day
            dt_to = datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59)
            query = query.filter(Event.start_time <= dt_to)
        except ValueError:
            pass

    # ── City / location filter ─────────────────────────────────────────────
    if city:
        query = query.filter(Event.location.ilike(f"%{city.strip()}%"))

    # ── Full-text search ───────────────────────────────────────────────────
    if search:
        term       = search.strip()
        term_lower = term.lower()

        relevance = case(
            (func.lower(Event.title) == term_lower,              100),
            (func.lower(Event.title).like(f"{term_lower}%"),      50),
            (Event.title.ilike(f"%{term}%"),                      20),
            (Event.location.ilike(f"%{term}%"),                   10),
            (Event.description.ilike(f"%{term}%"),                 5),
            else_=2,
        )

        filter_cond = or_(
            Event.title.ilike(f"%{term}%"),
            Event.location.ilike(f"%{term}%"),
            Event.category.ilike(f"%{term}%"),
            Event.description.ilike(f"%{term}%"),
        )

        query = (
            query
            .filter(filter_cond)
            .order_by(relevance.desc(), Event.start_time.asc())
            .limit(100)
        )
    else:
        query = query.order_by(Event.start_time.asc()).limit(limit)

    events = query.all()
    return [EventOut.from_orm_event(e) for e in events]


@router.post("/recommend", response_model=List[RecommendedEventOut])
def recommend(
    request: Request,
    body: RecommendRequest = RecommendRequest(),
    db: Session = Depends(get_db),
):
    user_id = get_optional_user(request)

    from datetime import datetime, timezone
    import numpy as np
    from python_backend.embeddings import get_cache, search_similar_in_db

    all_bookings     = db.query(Booking).all()
    all_interactions = db.query(UserInteraction).all() if user_id else []

    user_booked_ids = []
    interaction_ids  = []
    if user_id:
        user_booked_ids = [
            b.event_id for b in all_bookings
            if b.user_id == user_id and b.status == "confirmed"
        ]
        interaction_ids = [
            ix.event_id for ix in all_interactions
            if ix.event_id and ix.user_id == user_id
        ]

    cache = get_cache()
    history_ids  = set(user_booked_ids) | set(interaction_ids)
    profile_vecs = [cache[eid] for eid in history_ids if eid in cache]

    all_events = []
    if profile_vecs:
        profile = np.mean(profile_vecs, axis=0)
        top_ids = search_similar_in_db(
            profile, limit=300, exclude_ids=user_booked_ids
        )
        if top_ids:
            all_events = (
                db.query(Event)
                .filter(Event.id.in_(top_ids))
                .all()
            )

    if not all_events:
        now = datetime.now(timezone.utc)
        all_events = (
            db.query(Event)
            .filter(Event.start_time >= now)
            .order_by(Event.start_time.asc())
            .limit(300)
            .all()
        )
    if not all_events:
        all_events = (
            db.query(Event)
            .order_by(Event.start_time.desc())
            .limit(300)
            .all()
        )

    all_events_by_id = {e.id: e for e in all_events}

    recommendations = recommend_events(
        events=all_events,
        user_id=user_id,
        user_booked_event_ids=user_booked_ids,
        all_bookings=all_bookings,
        all_interactions=all_interactions,
        embedding_cache=cache,
        user_lat=body.userLat,
        user_lon=body.userLon,
        busy_slots=body.busySlots,
        top_n=50,
        all_events_by_id=all_events_by_id,
    )

    result = []
    for rec in recommendations:
        event = rec["event"]
        out = RecommendedEventOut(
            **EventOut.from_orm_event(event).model_dump(),
            matchScore=rec["matchScore"],
            matchReason=rec["matchReason"],
        )
        result.append(out)

    return result


@router.get("/categories", response_model=List[str])
def get_categories():
    return VALID_CATEGORIES


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return EventOut.from_orm_event(event)


@router.post("", response_model=EventOut, status_code=201)
def create_event(
    data: EventCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    event = Event(
        title=data.title,
        description=data.description,
        start_time=data.startTime,
        end_time=data.endTime,
        location=data.location,
        category=data.category,
        image_url=data.imageUrl,
        price=data.price,
        capacity=data.capacity,
        created_by=user_id,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    add_to_cache(event)
    return EventOut.from_orm_event(event)


@router.delete("/{event_id}", status_code=204)
def delete_event(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = require_user(request)

    event = (
        db.query(Event)
        .filter(Event.id == event_id, Event.created_by == user_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=404, detail="Event not found or not yours")

    db.query(UserInteraction).filter(UserInteraction.event_id == event_id).delete()
    db.query(Booking).filter(Booking.event_id == event_id).delete()
    db.delete(event)
    db.commit()
    remove_from_cache(event_id)
