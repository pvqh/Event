"""
Evaluation API routes.

GET  /api/evaluation/status   — check whether eval data exists (fast)
POST /api/evaluation/generate — run generate_eval_data script (idempotent)
GET  /api/evaluation/run      — run leave-one-out evaluation, return metrics
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from python_backend.database import get_db
from python_backend.models import User, Event

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


EVAL_EMAIL_PATTERN = "%@eval.sick-events"
EVAL_SYSTEM_EMAIL  = "eval_system@eval.sick-events"
EVAL_CREATED_BY    = "eval_synthetic_system"


@router.get("/status")
def eval_status(db: Session = Depends(get_db)):
    n_users = (
        db.query(func.count(User.id))
        .filter(User.email.like(EVAL_EMAIL_PATTERN))
        .filter(User.email != EVAL_SYSTEM_EMAIL)
        .scalar()
    ) or 0
    n_events = db.query(func.count(Event.id)).filter(Event.created_by == EVAL_CREATED_BY).scalar() or 0
    return {
        "has_eval_data": n_users > 0,
        "n_eval_users":  n_users,
        "n_eval_events": n_events,
    }


@router.post("/generate")
def generate_eval_data(db: Session = Depends(get_db)):
    """
    Generates synthetic evaluation data (idempotent — safe to call multiple times).
    """
    n_users = (
        db.query(func.count(User.id))
        .filter(User.email.like(EVAL_EMAIL_PATTERN))
        .filter(User.email != EVAL_SYSTEM_EMAIL)
        .scalar()
    ) or 0
    if n_users > 0:
        n_events = db.query(func.count(Event.id)).filter(Event.created_by == EVAL_CREATED_BY).scalar() or 0
        return {"status": "already_exists", "n_eval_users": n_users, "n_eval_events": n_events}

    try:
        from scripts.generate_eval_data import main as _generate
        _generate()
    except Exception as exc:
        import traceback
        return {"status": "error", "detail": str(exc), "trace": traceback.format_exc()[-2000:]}

    db.expire_all()
    n_users  = db.query(func.count(User.id)).filter(User.email.like("%@eval.sick-events")).scalar() or 0
    n_events = db.query(func.count(Event.id)).filter(Event.created_by == "eval_synthetic").scalar() or 0

    return {
        "status":        "created",
        "n_eval_users":  n_users,
        "n_eval_events": n_events,
    }


@router.get("/run")
def run_evaluation(db: Session = Depends(get_db)):
    """
    Runs leave-one-out evaluation for all four recommender systems.
    Returns Precision@K and NDCG@K for K ∈ {5, 10, 20}.
    This takes ~5-15 seconds depending on DB size.
    """
    from python_backend.evaluation import run_evaluation as _run
    return _run(db)
