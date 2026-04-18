"""
Hybrid recommendation engine — three scoring layers:

1. Content-based filtering   — Sentence embedding cosine similarity
                               (BAAI/bge-small-en-v1.5 via fastembed, stored in pgvector)
                               User profile = mean of booked + interacted event vectors.
                               Candidate pool selected via HNSW ANN search on the full
                               catalogue (up to 300 events).

2. Collaborative filtering   — TruncatedSVD (sklearn) on a scipy.sparse CSR matrix of
                               implicit feedback signals:
                               booking=1.0, click=0.5, view=0.3, search=0.2

3. Context scoring           — location proximity + calendar availability penalty
"""
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from datetime import datetime
from typing import List, Optional, Dict, Tuple
import logging

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

import math

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Haversine great-circle distance between two WGS-84 points (in km).
    Fast pure-Python — no external dependency needed.
    """
    R = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (math.sin(d_lat / 2) ** 2
         + math.cos(math.radians(lat1))
         * math.cos(math.radians(lat2))
         * math.sin(d_lon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


# ---------------------------------------------------------------------------
# Layer 1: Content-based filtering (semantic embeddings)
# ---------------------------------------------------------------------------

def get_content_based_scores(
    events: list,
    user_booked_event_ids: List[int],
    user_interaction_event_ids: List[int],
    embedding_cache: Dict[int, np.ndarray],
    all_events_by_id: Optional[Dict[int, object]] = None,
) -> Dict[int, float]:
    """
    Cosine similarity between each candidate event's embedding and a user
    profile vector built by averaging embeddings of events the user has
    booked or interacted with.

    Uses the in-memory cache filled by the background embedding thread.
    Events not yet computed receive a neutral 0.5 score; quality improves
    automatically as the background thread persists embeddings to the DB.

    Returns scores in [0, 1].  Score = 0.5 when no user history exists.
    """
    from python_backend.embeddings import get_cache

    if not events:
        return {}

    event_ids = [e.id for e in events]

    # Always pull the latest cache snapshot (background thread updates it).
    cache = get_cache()

    profile_event_ids = set(user_booked_event_ids) | set(user_interaction_event_ids)
    if not profile_event_ids:
        return {eid: 0.5 for eid in event_ids}

    # Build user profile from the mean of known-preference embeddings.
    profile_vecs = [cache[eid] for eid in profile_event_ids if eid in cache]
    if not profile_vecs:
        return {eid: 0.5 for eid in event_ids}

    user_profile = np.mean(profile_vecs, axis=0, keepdims=True)  # (1, 384)

    # Gather embeddings for candidate events (skip any not yet in cache).
    candidate_embs: List[np.ndarray] = []
    cached_ids: List[int] = []
    for eid in event_ids:
        if eid in cache:
            candidate_embs.append(cache[eid])
            cached_ids.append(eid)

    if not candidate_embs:
        return {eid: 0.5 for eid in event_ids}

    matrix = np.stack(candidate_embs)                        # (n, 384)
    sim_scores = cosine_similarity(user_profile, matrix)[0]  # (n,)

    # Default to neutral for events not yet in the cache.
    result = {eid: 0.5 for eid in event_ids}
    for i, eid in enumerate(cached_ids):
        result[eid] = float(sim_scores[i])

    return result


# ---------------------------------------------------------------------------
# Layer 2: Collaborative filtering (SVD with interaction signals)
# ---------------------------------------------------------------------------

def get_collaborative_scores(
    events: list,
    user_id: str,
    all_bookings: list,
    all_interactions: list,
) -> Dict[int, float]:
    """
    Matrix-factorisation (TruncatedSVD via sklearn + scipy.sparse) using
    enriched implicit feedback.  Fully compatible with NumPy 2.x.

    Signal weights:
      booking  → 1.0  (strongest — committed attendance)
      click    → 0.5  (clear interest)
      view     → 0.3  (passive exposure)
      search   → 0.2  (topical interest, no specific event)
    """
    try:
        from scipy.sparse import csr_matrix
        from sklearn.decomposition import TruncatedSVD
        from sklearn.preprocessing import LabelEncoder

        rows: Dict[Tuple[str, str], float] = {}

        for b in all_bookings:
            if b.status == "confirmed":
                key = (b.user_id, str(b.event_id))
                rows[key] = max(rows.get(key, 0.0), 1.0)

        for ix in all_interactions:
            if ix.event_id is None:
                continue
            key = (ix.user_id, str(ix.event_id))
            rows[key] = max(rows.get(key, 0.0), ix.weight)

        if len(rows) < 3:
            return {}

        users_list = [u for (u, _) in rows]
        events_list = [e for (_, e) in rows]
        ratings = list(rows.values())

        user_enc = LabelEncoder().fit(users_list)
        event_enc = LabelEncoder().fit(events_list)

        n_users = len(user_enc.classes_)
        n_events_idx = len(event_enc.classes_)

        if n_users < 2:
            return {}

        u_idx = user_enc.transform(users_list)
        e_idx = event_enc.transform(events_list)

        R = csr_matrix(
            (ratings, (u_idx, e_idx)),
            shape=(n_users, n_events_idx),
            dtype=np.float32,
        )

        n_factors = min(15, min(n_users, n_events_idx) - 1)
        if n_factors < 1:
            return {}

        svd = TruncatedSVD(n_components=n_factors, n_iter=10, random_state=42)
        U = svd.fit_transform(R)   # (n_users, n_factors)
        Vt = svd.components_       # (n_factors, n_events_idx)

        # Look up the requesting user
        if user_id not in user_enc.classes_:
            return {}

        u_pos = int(user_enc.transform([user_id])[0])
        user_vec = U[u_pos]        # (n_factors,)

        # Predict a score for each candidate event
        scores: Dict[int, float] = {}
        for event in events:
            eid_str = str(event.id)
            if eid_str not in event_enc.classes_:
                continue
            e_pos = int(event_enc.transform([eid_str])[0])
            raw = float(np.dot(user_vec, Vt[:, e_pos]))
            scores[event.id] = max(0.0, min(1.0, raw))

        return scores

    except Exception as exc:
        logger.warning("Collaborative filtering failed: %s", exc)
        return {}


# ---------------------------------------------------------------------------
# Layer 3a: Location context scoring (haversine distance)
# ---------------------------------------------------------------------------

def get_location_scores(
    events: list,
    user_lat: Optional[float],
    user_lon: Optional[float],
) -> Dict[int, float]:
    """
    Score events by real geographic distance from the user using the
    haversine formula.

    Distance bands:
      ≤  30 km → 1.0   (strongly local)
       30–100 km → 0.7  (nearby)
      100–300 km → 0.4  (same region)
         > 300 km → 0.1  (far away)
      no coords   → 0.5  (neutral — event not yet geocoded)

    Events within 30 km are effectively prioritised by this score.
    The location layer carries 15 % weight in the final hybrid score,
    so a near event can gain up to +15 pts over a far one.
    """
    if user_lat is None or user_lon is None:
        return {e.id: 0.5 for e in events}

    scores = {}
    for event in events:
        if event.latitude is None or event.longitude is None:
            scores[event.id] = 0.5
            continue

        km = _haversine_km(user_lat, user_lon, event.latitude, event.longitude)

        if km <= 30:
            score = 1.0
        elif km <= 100:
            score = 0.7
        elif km <= 300:
            score = 0.4
        else:
            score = 0.1

        scores[event.id] = score

    return scores


# ---------------------------------------------------------------------------
# Layer 3b: Calendar availability scoring
# ---------------------------------------------------------------------------

def get_availability_scores(
    events: list,
    busy_slots: Optional[list],
) -> Dict[int, float]:
    """
    Penalise events that overlap with the user's existing commitments.
    busy_slots: list of objects/dicts with 'start' and 'end' datetime fields.
    Returns 1.0 = freely available, 0.1 = conflicts with schedule.
    """
    if not busy_slots:
        return {e.id: 1.0 for e in events}

    scores = {}
    for event in events:
        try:
            ev_start = event.start_time
            ev_end = event.end_time
            if ev_start.tzinfo is None:
                from datetime import timezone
                ev_start = ev_start.replace(tzinfo=timezone.utc)
                ev_end = ev_end.replace(tzinfo=timezone.utc)
        except Exception:
            scores[event.id] = 1.0
            continue

        conflicted = False
        for slot in busy_slots:
            try:
                slot_start = slot.start
                slot_end = slot.end
                if slot_start.tzinfo is None:
                    from datetime import timezone
                    slot_start = slot_start.replace(tzinfo=timezone.utc)
                    slot_end = slot_end.replace(tzinfo=timezone.utc)
                if ev_start < slot_end and ev_end > slot_start:
                    conflicted = True
                    break
            except Exception:
                continue

        scores[event.id] = 0.1 if conflicted else 1.0

    return scores


# ---------------------------------------------------------------------------
# Match reason generator
# ---------------------------------------------------------------------------

def generate_match_reason(
    event,
    content_score: float,
    location_score: float,
    is_available: bool,
) -> str:
    category_reasons = {
        "Music": "🎵 Matches your music taste",
        "Concert": "🎤 Live music you'll love",
        "Workshop": "🛠️ Skill up at this hands-on workshop",
        "Business": "💼 Network with industry leaders",
        "Art": "🎨 Creative vibes incoming",
        "Sports": "⚡ Get active and energized",
        "Tech": "💻 Level up your tech game",
        "Food": "🍜 Foodie alert!",
        "Party": "🎉 Time to turn up",
        "Meetup": "🤝 People worth meeting",
    }

    base = category_reasons.get(event.category, "🔥 Trending in your area")

    if location_score > 0.6:
        base = f"📍 Near you — {base.split('—')[-1].strip() if '—' in base else base}"

    if content_score > 0.7:
        suffix = "highly similar to events you love"
    elif content_score > 0.4:
        suffix = "matches your vibe"
    elif event.price == 0:
        suffix = "and it's FREE!"
    elif not is_available:
        suffix = "you might want to rearrange your schedule"
    else:
        suffix = None

    return f"{base} — {suffix}" if suffix else base


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def recommend_events(
    events: list,
    user_id: Optional[str],
    user_booked_event_ids: List[int],
    all_bookings: list,
    all_interactions: list,
    embedding_cache: Dict[int, np.ndarray],
    user_lat: Optional[float] = None,
    user_lon: Optional[float] = None,
    busy_slots: Optional[list] = None,
    top_n: int = 50,
    all_events_by_id: Optional[Dict[int, object]] = None,
) -> List[dict]:
    """
    Hybrid recommender: semantic content + collaborative + context.

    Final score blend (when all signals available):
      30% content-based  (sentence embedding cosine similarity)
      40% collaborative  (SVD on implicit feedback)
      15% location context  (haversine distance — boosted ≤30 km)
      15% availability context

    Cold-start fallback (no collaborative data):
      50% content-based
      25% location context
      25% availability context
    """
    if not events:
        return []

    interaction_event_ids = [ix.event_id for ix in all_interactions if ix.event_id]

    content_scores = get_content_based_scores(
        events, user_booked_event_ids, interaction_event_ids, embedding_cache,
        all_events_by_id=all_events_by_id,
    )

    collab_scores: Dict[int, float] = {}
    if user_id:
        collab_scores = get_collaborative_scores(
            events, user_id, all_bookings, all_interactions
        )

    location_scores = get_location_scores(events, user_lat, user_lon)
    availability_scores = get_availability_scores(events, busy_slots)

    scored_events = []
    for event in events:
        if event.id in user_booked_event_ids:
            continue

        c_score = content_scores.get(event.id, 0.5)
        collab = collab_scores.get(event.id, None)
        loc = location_scores.get(event.id, 0.5)
        avail = availability_scores.get(event.id, 1.0)

        if collab is not None:
            hybrid = 0.30 * c_score + 0.40 * collab + 0.15 * loc + 0.15 * avail
        else:
            hybrid = 0.50 * c_score + 0.25 * loc + 0.25 * avail

        is_available = avail > 0.5
        match_score = round(hybrid * 100, 1)
        match_reason = generate_match_reason(event, c_score, loc, is_available)

        scored_events.append((event, hybrid, c_score, loc, match_score, match_reason))

    scored_events.sort(key=lambda x: x[1], reverse=True)

    results = []
    for event, _, c_score, loc, match_score, match_reason in scored_events[:top_n]:
        results.append({
            "event": event,
            "matchScore": match_score,
            "matchReason": match_reason,
        })

    return results
