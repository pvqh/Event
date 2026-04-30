# Load .env FIRST — before any module that reads env vars at import time.
# This makes `python -m python_backend.main` work out of the box locally
# without manually exporting variables.
import os
from dotenv import load_dotenv

load_dotenv()

import uvicorn
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from python_backend.database import init_db, SessionLocal
from python_backend.seed import seed_events

from python_backend.routes.auth import router as auth_router
from python_backend.routes.events import router as events_router
from python_backend.routes.bookings import router as bookings_router
from python_backend.routes.personal_events import router as personal_events_router
from python_backend.routes.interactions import router as interactions_router
from python_backend.routes.evaluation import router as evaluation_router


# ---------------------------------------------------------------------------
# Secure SPA-aware static file server
#
# StaticFiles validates that every resolved path stays within the root
# directory, preventing path traversal attacks entirely.  We subclass it
# to serve index.html for any path that doesn't resolve to a real file,
# which enables React client-side routing on hard-refresh / deep links.
# ---------------------------------------------------------------------------


class SPAStaticFiles(StaticFiles):
    """StaticFiles + SPA fallback.  Secure against path traversal by design.

    Route priority (Starlette/FastAPI):
      1. Exact API routes added via include_router() — always first.
      2. This mount at "/" — catches everything not matched above.

    When a request falls through to this mount:
      - /api/* paths get a JSON 404  (not the SPA shell).
      - All other paths get index.html so React Router can handle them.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        from starlette.responses import JSONResponse

        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404:
                # Return JSON for unknown API paths — never serve SPA HTML
                # for requests that look like API calls.
                if path == "api" or path.startswith("api/"):
                    return JSONResponse({"detail": "Not found"}, status_code=404)
                # For all other paths (client-side routes), serve the SPA shell.
                return await super().get_response("index.html", scope)
            raise


app = FastAPI(title="Sick Events API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routers — all /api/* paths are resolved BEFORE any static mount ──────
app.include_router(auth_router)
app.include_router(events_router)
app.include_router(bookings_router)
app.include_router(personal_events_router)
app.include_router(interactions_router)
app.include_router(evaluation_router)


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok", "service": "sick-events-python-api"}


# ── Production SPA static-file serving ───────────────────────────────────────
# In dev, Vite runs on :5000 and proxies /api/* here — the mount below is
# skipped because dist/public does not exist during development.
#
# After `npm run build`, FastAPI serves the compiled SPA directly.  All
# /api/* routes registered above take precedence over this catch-all mount.
# ---------------------------------------------------------------------------

DIST_DIR = Path(__file__).resolve().parent.parent / "dist" / "public"

if DIST_DIR.exists():
    app.mount(
        "/",
        SPAStaticFiles(directory=str(DIST_DIR), html=True),
        name="static-spa",
    )


@app.on_event("startup")
def startup():
    from python_backend.models import Base
    from python_backend.database import engine
    from sqlalchemy import text
    init_db()
    Base.metadata.create_all(bind=engine)

    # Create GIN trigram index on events.title so ILIKE searches are instant.
    with engine.connect() as conn:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS events_title_trgm_idx "
                "ON events USING gin(title gin_trgm_ops)"
            )
        )
        conn.commit()

    # Enable pgvector extension and set up the embedding column.
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        # Drop old BYTEA column if it exists (incompatible with vector type)
        col_type = conn.execute(
            text("""
            SELECT data_type FROM information_schema.columns
            WHERE table_name='events' AND column_name='embedding'
        """)
        ).scalar()

        if col_type == "bytea":
            print(
                "[pgvector] Migrating embedding column: BYTEA → vector(384)", flush=True
            )
            conn.execute(text("ALTER TABLE events DROP COLUMN embedding"))

        conn.execute(
            text("ALTER TABLE events ADD COLUMN IF NOT EXISTS embedding vector(384)")
        )

        # HNSW index for sub-millisecond approximate nearest-neighbour search.
        # Uses cosine distance (matching our L2-normalised vectors).
        conn.execute(
            text("""
            CREATE INDEX IF NOT EXISTS events_embedding_hnsw
            ON events USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """)
        )
        conn.commit()
    print("[pgvector] vector(384) column + HNSW index ready.", flush=True)

    # ── lat/lon columns for geographic distance scoring ───────────────────────
    with engine.connect() as conn:
        conn.execute(
            text(
                "ALTER TABLE events ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE events ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION"
            )
        )
        conn.commit()
    print("[geo] latitude/longitude columns ready.", flush=True)

    db = SessionLocal()
    try:
        seed_events(db)

        # Load already-computed embeddings from DB into in-memory cache (fast).
        from python_backend.embeddings import load_from_db, compute_and_persist

        loaded = load_from_db(db)

        import threading

        # Background thread 1: compute + persist sentence embeddings.
        def _background_embed(session_factory):
            bg_db = session_factory()
            try:
                compute_and_persist(bg_db)
            except Exception as exc:
                import traceback

                print(f"[embeddings] Background compute FAILED: {exc}", flush=True)
                traceback.print_exc()
            finally:
                bg_db.close()

        # Background thread 2: geocode unique location strings via Nominatim
        # and store lat/lon on every matching event row.
        def _background_geocode(session_factory):
            from python_backend.geocoding import geocode_missing_events

            bg_db = session_factory()
            try:
                geocode_missing_events(bg_db)
            except Exception as exc:
                import traceback

                print(f"[geo] Background geocode FAILED: {exc}", flush=True)
                traceback.print_exc()
            finally:
                bg_db.close()

        from python_backend.database import SessionLocal as _SL

        threading.Thread(target=_background_embed, args=(_SL,), daemon=True).start()
        threading.Thread(target=_background_geocode, args=(_SL,), daemon=True).start()
    finally:
        db.close()

    print("[FastAPI] Sick Events Python backend started on port 8000", flush=True)


if __name__ == "__main__":
    port = int(os.environ.get("PYTHON_PORT", "8000"))
    uvicorn.run("python_backend.main:app", host="0.0.0.0", port=port, reload=False)
