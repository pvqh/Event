-- =============================================================================
-- Usage:  psql $DATABASE_URL -f scripts/setup_db.sql
--    or:  python3 scripts/setup_db.py
--
-- The Python backend (FastAPI + SQLAlchemy) manages all tables.
-- =============================================================================

-- ── Extensions ────────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS pg_trgm;     
CREATE EXTENSION IF NOT EXISTS pgcrypto;    
CREATE EXTENSION IF NOT EXISTS vector;      

-- ── users ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id                  VARCHAR PRIMARY KEY DEFAULT gen_random_uuid(),
    email               VARCHAR UNIQUE,
    password_hash       VARCHAR,
    first_name          VARCHAR,
    last_name           VARCHAR,
    profile_image_url   VARCHAR,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ── events ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS events (
    id          SERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    start_time  TIMESTAMPTZ NOT NULL,
    end_time    TIMESTAMPTZ NOT NULL,
    location    TEXT NOT NULL,
    category    TEXT NOT NULL,
    image_url   TEXT,
    price       INTEGER DEFAULT 0,
    capacity    INTEGER,
    longtitude  DOUBLE PRECISION,
    latitude    DOUBLE PRECISION,
    embedding   vector(384),
    created_by  TEXT REFERENCES users(id),
    created_at  TIMESTAMPTZ DEFAULT NOW(),
);


CREATE INDEX IF NOT EXISTS events_title_trgm_idx
    ON events USING gin (title gin_trgm_ops);

CREATE INDEX IF NOT EXISTS events_embedding_hnsw
    ON events USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- ── bookings ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS bookings (
    id          SERIAL PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id),
    event_id    INTEGER NOT NULL REFERENCES events(id),
    status      TEXT NOT NULL DEFAULT 'confirmed',
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── personal_events ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS personal_events (
    id          SERIAL PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id),
    title       TEXT NOT NULL,
    description TEXT,
    start_time  TIMESTAMPTZ NOT NULL,
    end_time    TIMESTAMPTZ NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── user_interactions ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS user_interactions (
    id          SERIAL PRIMARY KEY,
    user_id     TEXT NOT NULL,
    action      TEXT NOT NULL,       -- 'click' | 'view' | 'search'
    event_id    INTEGER,             -- NULL for search interactions
    query       TEXT,                -- NULL for non-search interactions
    weight      DOUBLE PRECISION NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

