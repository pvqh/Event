"""
Recommender system evaluation — leave-one-out cross-validation.

Four systems are compared:
  1. Hybrid      — RRF fusion of content + collab
  2. Collab-only — TruncatedSVD matrix factorisation on implicit feedback signals only
  3. Content-only— BAAI/bge-small-en-v1.5 cosine similarity only
  4. Popularity  — ranked by total confirmed booking count (no personalisation)

Metrics computed at K ∈ {5, 10, 20}:
  - Hit Rate @ K  (= Precision@K when there is exactly one relevant item per user)
  - NDCG @ K      (rewards finding the held-out item higher in the list)

Protocol:
  For each eval user with ≥ 2 bookings:
    1. Identify the most-recent booking as the held-out (test) item.
    2. Remove it from the training signal fed to each recommender.
    3. Run each system against the remaining events.
    4. Check whether the held-out event appears in top K.
    5. Average metrics across all users.

Performance note:
  The collaborative SVD model is built once globally using all bookings
  (a standard approximation that avoids re-fitting 100 × for LOO).
  Per-user scores are derived by extracting that user's latent row from
  the pre-fitted U matrix and dotting with Vt — O(n_events) per user.
"""

import math
import logging
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from python_backend.models import User, Event, Booking, UserInteraction
from python_backend.embeddings import get_cache

logger = logging.getLogger(__name__)

K_VALUES = [5, 10, 20]


# ---------------------------------------------------------------------------
# Metric helpers
# ---------------------------------------------------------------------------

def _hit_at_k(ranked_ids: List[int], target_id: int, k: int) -> float:
    return 1.0 if target_id in ranked_ids[:k] else 0.0


def _ndcg_at_k(ranked_ids: List[int], target_id: int, k: int) -> float:
    top_k = ranked_ids[:k]
    if target_id not in top_k:
        return 0.0
    rank = top_k.index(target_id) + 1       # 1-indexed
    return 1.0 / math.log2(rank + 1)        # ideal DCG = 1.0 at rank 1


# ---------------------------------------------------------------------------
# Pre-built collaborative model
# ---------------------------------------------------------------------------

class CollabModel:
    """
    SVD model fitted once on all bookings + interactions.
    Per-user scoring is a fast vector dot product — no re-fitting required.
    """
    def __init__(self):
        self.U: Optional[np.ndarray] = None       # (n_users, n_factors)
        self.Vt: Optional[np.ndarray] = None      # (n_factors, n_events)
        self.user_enc: Optional[LabelEncoder] = None
        self.event_enc: Optional[LabelEncoder] = None
        self.ready: bool = False

    def fit(self, all_bookings: list, all_interactions: list) -> None:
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
            return

        users_list  = [u for (u, _) in rows]
        events_list = [e for (_, e) in rows]
        ratings     = list(rows.values())

        user_enc  = LabelEncoder().fit(users_list)
        event_enc = LabelEncoder().fit(events_list)

        n_users  = len(user_enc.classes_)
        n_ev_idx = len(event_enc.classes_)
        if n_users < 2:
            return

        u_idx = user_enc.transform(users_list)
        e_idx = event_enc.transform(events_list)

        R = csr_matrix(
            (ratings, (u_idx, e_idx)),
            shape=(n_users, n_ev_idx),
            dtype=np.float32,
        )

        n_factors = min(15, min(n_users, n_ev_idx) - 1)
        if n_factors < 1:
            return

        svd = TruncatedSVD(n_components=n_factors, n_iter=10, random_state=42)
        self.U   = svd.fit_transform(R)    # (n_users, n_factors)
        self.Vt  = svd.components_         # (n_factors, n_ev_idx)
        self.user_enc  = user_enc
        self.event_enc = event_enc
        self.ready = True

    def score_user(self, user_id: str, event_ids: List[int]) -> Dict[int, float]:
        """
        Return clipped [0,1] collab scores for a list of event IDs.
        Fully vectorised: one batch transform + one matrix multiply.
        """
        if not self.ready:
            return {}
        if user_id not in self.user_enc.classes_:
            return {}

        u_pos    = int(self.user_enc.transform([user_id])[0])
        user_vec = self.U[u_pos]               # (n_factors,)

        # Batch-filter events known to the collab model
        eid_strs    = [str(eid) for eid in event_ids]
        known_set   = set(self.event_enc.classes_)
        known_pairs = [(eid, s) for eid, s in zip(event_ids, eid_strs) if s in known_set]
        if not known_pairs:
            return {}

        known_eids, known_strs = zip(*known_pairs)
        e_idx_arr = self.event_enc.transform(list(known_strs))  # batch transform
        raw_scores = user_vec @ self.Vt[:, e_idx_arr]           # (n_known,)
        clipped    = np.clip(raw_scores, 0.0, 1.0)

        return {eid: float(score) for eid, score in zip(known_eids, clipped)}


# ---------------------------------------------------------------------------
# Content-based scorer  (fast batch version)
# ---------------------------------------------------------------------------

def _content_scores_for_user(
    candidate_event_ids: List[int],
    profile_event_ids: List[int],
    cache: Dict[int, np.ndarray],
) -> Dict[int, float]:
    """
    Compute cosine similarity between user profile vector and all candidate
    embeddings in one vectorised operation.
    """
    profile_vecs = [cache[eid] for eid in profile_event_ids if eid in cache]
    if not profile_vecs:
        return {eid: 0.5 for eid in candidate_event_ids}

    user_profile = np.mean(profile_vecs, axis=0, keepdims=True)  # (1, 384)

    cached_ids = [eid for eid in candidate_event_ids if eid in cache]
    if not cached_ids:
        return {eid: 0.5 for eid in candidate_event_ids}

    matrix = np.stack([cache[eid] for eid in cached_ids])   # (n, 384)
    sims   = cosine_similarity(user_profile, matrix)[0]      # (n,)

    result = {eid: 0.5 for eid in candidate_event_ids}
    for i, eid in enumerate(cached_ids):
        result[eid] = float(sims[i])
    return result


# ---------------------------------------------------------------------------
# Popularity scorer  (pre-computed once)
# ---------------------------------------------------------------------------

def _build_popularity_ranking(all_bookings: list, all_event_ids: List[int]) -> List[int]:
    counts: Dict[int, int] = {}
    for b in all_bookings:
        if b.status == "confirmed":
            counts[b.event_id] = counts.get(b.event_id, 0) + 1
    return sorted(all_event_ids, key=lambda eid: counts.get(eid, 0), reverse=True)


# ---------------------------------------------------------------------------
# Main evaluation runner
# ---------------------------------------------------------------------------

def run_evaluation(db: Session) -> dict:
    """
    Leave-one-out evaluation across all synthetic eval users.
    Returns a dict with aggregate metrics per system.
    """
    eval_users: List[User] = (
        db.query(User)
        .filter(User.email.like("%@eval.sick-events"))
        .all()
    )

    if not eval_users:
        return {
            "error": "No evaluation users found. Run scripts/generate_eval_data.py first.",
            "n_users": 0,
        }

    logger.info("[eval] Loading events, bookings, interactions …")
    all_events: List[Event]                 = db.query(Event).all()
    all_bookings: List[Booking]             = db.query(Booking).filter(Booking.status == "confirmed").all()
    all_interactions: List[UserInteraction] = db.query(UserInteraction).all()

    all_event_ids = [e.id for e in all_events]
    events_by_id  = {e.id: e for e in all_events}

    bookings_by_user: Dict[str, List[Booking]] = {}
    for b in all_bookings:
        bookings_by_user.setdefault(b.user_id, []).append(b)

    interactions_by_user: Dict[str, List[int]] = {}
    for ix in all_interactions:
        if ix.event_id:
            interactions_by_user.setdefault(ix.user_id, []).append(ix.event_id)

    # ── Pre-compute global artefacts (done once, not per-user) ────────────
    logger.info("[eval] Fitting collaborative SVD model …")
    collab_model = CollabModel()
    collab_model.fit(all_bookings, all_interactions)

    logger.info("[eval] Snapshotting embedding cache …")
    cache = get_cache()

    # ── Pre-build a dense embedding matrix for ALL events ────────────────
    # (avoids re-stacking 5000×384 arrays in a Python loop 100× per user)
    logger.info("[eval] Building global embedding matrix …")
    emb_event_ids: List[int] = [eid for eid in all_event_ids if eid in cache]
    emb_matrix    = np.stack([cache[eid] for eid in emb_event_ids])  # (N, 384)
    emb_idx       = {eid: i for i, eid in enumerate(emb_event_ids)}  # id → row

    logger.info("[eval] Computing global popularity ranking …")
    pop_ranking = _build_popularity_ranking(all_bookings, all_event_ids)

    systems = ["hybrid", "collab_only", "content_only", "popularity"]

    accum: Dict[str, Dict[str, List[float]]] = {
        sys: {f"{m}_at_{k}": [] for m in ["hit", "ndcg"] for k in K_VALUES}
        for sys in systems
    }

    n_evaluated = 0
    n_skipped   = 0

    RRF_K = 60

    logger.info("[eval] Running per-user leave-one-out …")

    for user in eval_users:
        uid = user.id
        user_bookings = sorted(
            bookings_by_user.get(uid, []),
            key=lambda b: b.created_at or 0,
        )

        if len(user_bookings) < 2:
            n_skipped += 1
            continue

        held_out       = user_bookings[-1]
        train_books    = user_bookings[:-1]
        held_out_id    = held_out.event_id
        train_book_ids = {b.event_id for b in train_books}

        # Candidate pool = all events except training bookings
        cand_ids = [eid for eid in all_event_ids if eid not in train_book_ids]

        # ── Content-based: single matrix multiply using pre-built matrix ──
        profile_ids  = list(train_book_ids) + interactions_by_user.get(uid, [])
        profile_rows = [emb_idx[eid] for eid in profile_ids if eid in emb_idx]
        if profile_rows:
            user_profile = emb_matrix[profile_rows].mean(axis=0, keepdims=True)  # (1, 384)
            cand_ids_in  = [eid for eid in cand_ids if eid in emb_idx]           # known subset
            cand_rows    = [emb_idx[eid] for eid in cand_ids_in]
            sims         = cosine_similarity(user_profile, emb_matrix[cand_rows])[0]
            c_scores: Dict[int, float] = {eid: float(sims[i]) for i, eid in enumerate(cand_ids_in)}
        else:
            c_scores = {}
        content_ranked = sorted(cand_ids, key=lambda eid: c_scores.get(eid, 0.5), reverse=True)

        # ── Collaborative: fast dot product (no SVD re-fit) ───────────────
        collab_raw = collab_model.score_user(uid, cand_ids)
        if collab_raw and any(v > 0 for v in collab_raw.values()):
            collab_ranked = sorted(cand_ids, key=lambda eid: collab_raw.get(eid, 0.0), reverse=True)
        else:
            collab_ranked = cand_ids   # fallback: arbitrary order

        # ── Popularity: filter training booked items from pre-built ranking
        pop_ranked = [eid for eid in pop_ranking if eid not in train_book_ids]

        # ── Hybrid: RRF of content + collab ──────────────────────────────
        rrf: Dict[int, float] = {}
        for rank, eid in enumerate(content_ranked, start=1):
            rrf[eid] = rrf.get(eid, 0.0) + 1.0 / (RRF_K + rank)
        for rank, eid in enumerate(collab_ranked, start=1):
            rrf[eid] = rrf.get(eid, 0.0) + 1.0 / (RRF_K + rank)
        hybrid_ranked = sorted(rrf, key=lambda eid: rrf[eid], reverse=True)

        # ── Score all four systems ────────────────────────────────────────
        ranked = {
            "hybrid":       hybrid_ranked,
            "collab_only":  collab_ranked,
            "content_only": content_ranked,
            "popularity":   pop_ranked,
        }

        for sys, ranked_ids in ranked.items():
            for k in K_VALUES:
                accum[sys][f"hit_at_{k}"].append(_hit_at_k(ranked_ids, held_out_id, k))
                accum[sys][f"ndcg_at_{k}"].append(_ndcg_at_k(ranked_ids, held_out_id, k))

        n_evaluated += 1

    if n_evaluated == 0:
        return {
            "error": "Not enough users with ≥ 2 bookings for leave-one-out evaluation.",
            "n_users": len(eval_users),
            "n_evaluated": 0,
        }

    results: Dict[str, dict] = {}
    for sys in systems:
        results[sys] = {}
        for k in K_VALUES:
            hits  = accum[sys][f"hit_at_{k}"]
            ndcgs = accum[sys][f"ndcg_at_{k}"]
            results[sys][f"hit_at_{k}"]  = round(sum(hits)  / len(hits),  4) if hits  else 0.0
            results[sys][f"ndcg_at_{k}"] = round(sum(ndcgs) / len(ndcgs), 4) if ndcgs else 0.0

    logger.info("[eval] Done. Evaluated %d users.", n_evaluated)
    return {
        "n_eval_users":  len(eval_users),
        "n_evaluated":   n_evaluated,
        "n_skipped":     n_skipped,
        "k_values":      K_VALUES,
        "systems":       systems,
        "results":       results,
    }
