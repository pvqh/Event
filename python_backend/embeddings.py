"""
pgvector-backed embedding store for event similarity.

Architecture
────────────
• events.embedding  vector(384)   — stored natively in PostgreSQL via pgvector
• HNSW index on (embedding vector_cosine_ops) — sub-ms ANN search

At startup
  1. load_from_db()  – read all stored vectors into the in-memory dict (fast,
                       no ONNX needed)
  2. compute_and_persist() – background thread fills gaps, saves to DB

On every recommendation request
  • get_content_based_scores() uses the in-memory cache for Python-side scoring
  • OR search_similar_in_db() uses the HNSW index for DB-side pre-filtering
    (faster for large catalogues — offloads cosine distance to Postgres)

Model: BAAI/bge-small-en-v1.5 via fastembed  (384-d, L2-normalised, ~130 MB)
"""
import numpy as np
import logging
import threading
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

_model = None
_model_lock = threading.Lock()
_cache: Dict[int, np.ndarray] = {}   # event_id → 384-dim unit vector

DIMS = 384


# ── internal helpers ──────────────────────────────────────────────────────────

def _get_model():
    global _model
    with _model_lock:
        if _model is None:
            from fastembed import TextEmbedding
            print("[embeddings] Loading BAAI/bge-small-en-v1.5 …", flush=True)
            _model = TextEmbedding("BAAI/bge-small-en-v1.5")
            print("[embeddings] Model ready.", flush=True)
        return _model


def _build_text(event) -> str:
    """
    Short document for encoding: title + category + first 80 chars of
    description + location.  Keeping texts short is important on CPU —
    ONNX attention cost grows quadratically with sequence length.
    """
    desc = (event.description or "")[:80]
    parts = [
        event.title or "",
        event.category or "",
        desc,
        event.location or "",
    ]
    return " ".join(p for p in parts if p).lower()


def _to_ndarray(v) -> np.ndarray:
    """Normalise whatever pgvector/SQLAlchemy returns into a float32 ndarray."""
    if isinstance(v, np.ndarray):
        return v.astype(np.float32)
    return np.array(v, dtype=np.float32)


# ── startup helpers ───────────────────────────────────────────────────────────

def load_from_db(db_session) -> int:
    """
    Populate the in-memory cache from vectors already stored in Postgres.
    CPU-only — deserialises pgvector floats; typically finishes in < 1 s
    for 5 000 events.
    """
    from python_backend.models import Event
    rows = (
        db_session.query(Event.id, Event.embedding)
        .filter(Event.embedding.isnot(None))
        .all()
    )
    loaded = 0
    for event_id, vec in rows:
        try:
            _cache[event_id] = _to_ndarray(vec)
            loaded += 1
        except Exception:
            pass
    print(f"[embeddings] Loaded {loaded} vectors from DB.", flush=True)
    return loaded


def compute_and_persist(db_session) -> None:
    """
    Compute embeddings for all events that still have embedding IS NULL,
    write each batch to the DB (vector type), and update the in-memory cache.
    Designed to run inside a daemon thread — progress logged to stdout.
    """
    from python_backend.models import Event
    from python_backend.database import SessionLocal

    missing = (
        db_session.query(Event)
        .filter(Event.embedding.is_(None))
        .all()
    )
    if not missing:
        print("[embeddings] All events already have embeddings.", flush=True)
        return

    model = _get_model()
    n = len(missing)
    print(f"[embeddings] Computing embeddings for {n} events …", flush=True)

    CHUNK = 64
    computed = 0
    for start in range(0, n, CHUNK):
        chunk = missing[start : start + CHUNK]
        texts = [_build_text(e) for e in chunk]
        try:
            embs = list(model.embed(texts, batch_size=32))
        except Exception as exc:
            logger.warning("[embeddings] Batch encode failed: %s", exc)
            continue

        write_db = SessionLocal()
        try:
            for event, emb in zip(chunk, embs):
                arr = _to_ndarray(emb)
                _cache[event.id] = arr
                # pgvector accepts a plain Python list or numpy array
                write_db.query(Event).filter(Event.id == event.id).update(
                    {"embedding": arr.tolist()}
                )
            write_db.commit()
        except Exception as exc:
            write_db.rollback()
            logger.warning("[embeddings] DB write failed: %s", exc)
        finally:
            write_db.close()

        computed += len(chunk)
        print(f"[embeddings] … {computed}/{n} computed & saved", flush=True)

    print(
        f"[embeddings] Background embedding done. Cache: {len(_cache)} vectors.",
        flush=True,
    )


# ── ANN search (uses the HNSW index) ─────────────────────────────────────────

def search_similar_in_db(
    profile_vec: np.ndarray,
    limit: int = 150,
    exclude_ids: Optional[List[int]] = None,
) -> List[int]:
    """
    Use the HNSW index to find the top-`limit` events closest (cosine
    distance) to `profile_vec`.  Returns a list of event IDs, nearest first.

    This is the core pgvector upgrade: instead of scoring every event in
    Python, we let Postgres do the heavy lifting with an indexed ANN query.

    Requires events.embedding to be populated (NULL rows are skipped by the
    index automatically).
    """
    from python_backend.database import engine
    from sqlalchemy import text

    exclude_ids = exclude_ids or []
    vec_str = "[" + ",".join(f"{x:.6f}" for x in profile_vec.tolist()) + "]"

    # Embed vec_str directly into the SQL to avoid SQLAlchemy misinterpreting
    # :vec::vector (it would split at the second colon, breaking the cast).
    if exclude_ids:
        placeholder = ",".join(str(i) for i in exclude_ids)
        sql = text(f"""
            SELECT id
            FROM events
            WHERE embedding IS NOT NULL
              AND id NOT IN ({placeholder})
            ORDER BY embedding <=> '{vec_str}'::vector
            LIMIT :lim
        """)
    else:
        sql = text(f"""
            SELECT id
            FROM events
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> '{vec_str}'::vector
            LIMIT :lim
        """)

    try:
        with engine.connect() as conn:
            # Raise ef_search so HNSW explores enough candidates for large limits.
            # Default is 40; we need at least `limit` for accurate top-k.
            ef = max(100, limit)
            conn.execute(text(f"SET hnsw.ef_search = {ef}"))
            rows = conn.execute(sql, {"lim": limit}).fetchall()
        return [row[0] for row in rows]
    except Exception as exc:
        logger.warning("[embeddings] search_similar_in_db failed: %s", exc)
        return []


# ── on-demand encoding (small sets) ──────────────────────────────────────────

def ensure_cached(events: list) -> None:
    """
    Encode any events not yet in the in-memory cache and persist to DB.
    Only use for small sets (e.g. a user's history events).
    """
    missing = [e for e in events if e.id not in _cache]
    if not missing:
        return

    from python_backend.database import SessionLocal
    from python_backend.models import Event as EventModel

    model = _get_model()
    texts = [_build_text(e) for e in missing]
    ids   = [e.id for e in missing]
    try:
        embs = list(model.embed(texts, batch_size=32))
    except Exception as exc:
        logger.warning("[embeddings] ensure_cached encode failed: %s", exc)
        return

    write_db = SessionLocal()
    try:
        for eid, emb in zip(ids, embs):
            arr = _to_ndarray(emb)
            _cache[eid] = arr
            write_db.query(EventModel).filter(EventModel.id == eid).update(
                {"embedding": arr.tolist()}
            )
        write_db.commit()
        print(
            f"[embeddings] +{len(missing)} on-demand (cache: {len(_cache)})",
            flush=True,
        )
    except Exception as exc:
        write_db.rollback()
        logger.warning("[embeddings] ensure_cached DB write failed: %s", exc)
    finally:
        write_db.close()


def add_to_cache(event) -> None:
    """Encode a newly created event and store in cache + DB."""
    from python_backend.database import SessionLocal
    from python_backend.models import Event as EventModel

    try:
        model = _get_model()
        arr = _to_ndarray(list(model.embed([_build_text(event)], batch_size=1))[0])
        _cache[event.id] = arr
        db = SessionLocal()
        try:
            db.query(EventModel).filter(EventModel.id == event.id).update(
                {"embedding": arr.tolist()}
            )
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        logger.warning("[embeddings] add_to_cache failed for event %d: %s", event.id, exc)


def remove_from_cache(event_id: int) -> None:
    """Evict a deleted event's vector from the in-memory cache."""
    _cache.pop(event_id, None)


def get_cache() -> Dict[int, np.ndarray]:
    """Return a reference to the live cache dict (O(1), not a copy)."""
    return _cache
