# Sick Events — Project Architecture & Technical Walkthrough

---

## File Tree

```
sick-events/
│
├── python_backend/              ← FastAPI backend (Python, port 8000)
│   ├── main.py                  ← App entry point + startup lifecycle
│   ├── database.py              ← SQLAlchemy engine + session factory
│   ├── models.py                ← ORM table definitions + Pydantic schemas
│   ├── auth_utils.py            ← JWT sign/verify + bcrypt password hashing
│   ├── geocoding.py             ← Nominatim reverse-geocoder (lat/lon fill)
│   ├── embeddings.py            ← fastembed model + pgvector cache
│   ├── recommender.py           ← 3-layer hybrid recommendation engine
│   ├── seed.py                  ← DB seeder (only runs if events table empty)
│   └── routes/
│       ├── auth.py              ← POST /api/auth/register, /login, /logout, /me
│       ├── events.py            ← GET/POST/DELETE /api/events + /recommend
│       ├── bookings.py          ← GET/POST /api/bookings + cancel
│       ├── personal_events.py   ← Private calendar entries (not public events)
│       └── interactions.py      ← POST /api/interactions (click/view/search signals)
│
├── client/src/                  ← React frontend (TypeScript + Vite, port 5000)
│   ├── App.tsx                  ← Router + global providers (auth, query client)
│   ├── main.tsx                 ← React DOM mount point
│   ├── pages/
│   │   ├── Home.tsx             ← Discovery page: search bar, filter sheet, event grid
│   │   ├── EventDetails.tsx     ← Single event view + booking button
│   │   ├── AuthPage.tsx         ← Login / sign-up form
│   │   ├── Profile.tsx          ← User's bookings + created events
│   │   ├── Calendar.tsx         ← Personal calendar (personal + booked events)
│   │   ├── CreateEvent.tsx      ← Form to create and publish a new event
│   │   └── not-found.tsx        ← 404 fallback
│   ├── components/
│   │   ├── EventCard.tsx        ← Reusable card (image, title, date, price, match score)
│   │   ├── BookingDialog.tsx    ← Confirm booking modal
│   │   ├── Navbar.tsx           ← Top navigation bar
│   │   └── ui/                  ← shadcn/ui primitives (Button, Input, Sheet, etc.)
│   ├── hooks/
│   │   ├── use-auth.ts          ← Auth state + login/logout mutations
│   │   ├── use-events.ts        ← All event queries (search, filters, recommend, CRUD)
│   │   ├── use-toast.ts         ← Toast notifications
│   │   └── use-mobile.tsx       ← Responsive breakpoint hook
│   └── lib/
│       └── queryClient.ts       ← TanStack Query client + auth-aware fetch helper
│
├── scripts/
│   ├── fetch_kudago.py          ← Scrapes KudaGo API → data/kudago_events.csv
│   ├── import_kudago.py         ← Loads CSV into PostgreSQL events table
│   ├── import_csv.py            ← (Legacy) old flat-file importer
│   ├── setup_db.py              ← One-time DB schema setup helper
│   └── setup_db.sql             ← Raw SQL schema (pgvector, HNSW index, tables)
│
├── data/
│   └── kudago_events.csv        ← 208 real KudaGo events (fetched from API)
│
├── shared/
│   └── routes.ts                ← Shared API route constants (frontend + backend in sync)
│
└── vite.config.ts / tailwind.config.ts / tsconfig.json  ← Frontend build config
```

---

## Architecture Overview

```
Browser (React + Vite :5000)
        │
        │  /api/*  →  proxy to :8000
        │  all else →  Vite serves index.html
        ▼
FastAPI (Python :8000)
        │
        ├── JWT auth middleware
        ├── /api/events      ─┐
        ├── /api/bookings     │→ SQLAlchemy ORM
        ├── /api/interactions  │→ PostgreSQL DB
        ├── /api/personal-events │
        └── /api/auth        ─┘
                                │
                         pgvector extension
                         (HNSW index on embeddings)
```

In development, Vite's dev server runs at `:5000` and its proxy forwards every `/api/*` call to FastAPI on `:8000`. In production, FastAPI serves the compiled Vite bundle directly as static files — one single process handles everything.

---

## Technologies

| Layer | Technology | Why |
|---|---|---|
| Frontend framework | React 18 + TypeScript | Component model, type safety |
| Build tool | Vite | Fast HMR, TS/JSX transform |
| Routing (frontend) | Wouter | Tiny client-side router |
| Data fetching | TanStack Query v5 | Cache, loading states, invalidation |
| UI components | shadcn/ui + Radix | Accessible, unstyled primitives |
| Styling | Tailwind CSS | Utility-first, dark mode |
| Animations | Framer Motion | Page-enter transitions on cards |
| Backend framework | FastAPI + Uvicorn | Async Python, auto Swagger docs |
| ORM | SQLAlchemy 2 | Python-native DB access |
| Database | PostgreSQL | Relational + pgvector extension |
| Vector search | pgvector | HNSW approximate nearest-neighbour |
| Embeddings | fastembed (ONNX) | CPU-friendly, no PyTorch needed |
| Embedding model | BAAI/bge-small-en-v1.5 | 384-dim, multilingual, ~130 MB |
| Auth | JWT (HS256) + bcrypt | Stateless tokens, password hashing |
| Geocoding | Nominatim (OSM) | Free lat/lon lookup |
| Data source | KudaGo public API | Real Russian event listings |
| ML (collab filtering) | scikit-learn TruncatedSVD + scipy.sparse | Lightweight matrix factorisation |
| Maths | NumPy | Vectors, matrix ops |

---

## File Responsibilities

### Backend

**`python_backend/main.py`**
The application entry point. Registers all API routers, adds CORS middleware, and runs a startup lifecycle that:
- Creates database tables via SQLAlchemy
- Enables the `pg_trgm` extension (for fast ILIKE search)
- Enables the `pgvector` extension and creates the HNSW index
- Adds `latitude`/`longitude` columns if they don't exist
- Launches two background threads: one for computing embeddings, one for geocoding

**`python_backend/database.py`**
Creates the SQLAlchemy engine from `DATABASE_URL`, provides `SessionLocal` (the session factory), and exports `get_db` as a FastAPI dependency for injecting DB sessions into route handlers.

**`python_backend/models.py`**
Defines all five database tables as SQLAlchemy ORM classes, and all Pydantic request/response schemas:
- `User` — registered users (UUID primary key, email, bcrypt password hash)
- `Event` — the central entity (title, description, times, location, category, image URL, price, capacity, `embedding vector(384)`, lat/lon)
- `Booking` — user ↔ event attendance record (status: confirmed/cancelled)
- `PersonalEvent` — private calendar entries that don't appear publicly
- `UserInteraction` — behavioural signals (click, view, search) with a `weight` float used by the recommender

**`python_backend/auth_utils.py`**
Handles the entire authentication layer:
- `hash_password` / `verify_password` — bcrypt (72-byte truncation enforced)
- `sign_token` — creates HS256 JWT with 7-day expiry, `sub` = user UUID
- `get_optional_user` — reads `Authorization: Bearer <token>`, returns user ID or None
- `require_user` — wraps the above, raises HTTP 401 if no valid token

**`python_backend/geocoding.py`**
Runs at startup (background thread). Queries Nominatim (OpenStreetMap) to convert location strings like "Yekaterinburg" into decimal lat/lon coordinates. Deduplicates: if 50 events share the same location string, only one API call is made and all 50 rows are updated. Rate-limited to 1 request per 1.1 seconds to respect Nominatim's terms.

**`python_backend/embeddings.py`**
Manages the semantic embedding pipeline:
- Loads the `BAAI/bge-small-en-v1.5` model via `fastembed` (ONNX, no PyTorch)
- Maintains an in-memory dict `_cache: {event_id → np.ndarray(384)}` for fast access
- `load_from_db()` — at startup, reads all stored vectors out of the `events.embedding` column into `_cache`
- `compute_and_persist()` — background thread, encodes any events with NULL embeddings in batches of 64, saves back to DB
- `search_similar_in_db()` — issues a pgvector `ORDER BY embedding <=> '...'::vector` query using the HNSW index, returning the top-N nearest event IDs

**`python_backend/recommender.py`**
The full hybrid recommendation engine. See the detailed section below.

**`python_backend/routes/events.py`**
`GET /api/events` — list/search events. Supports query params: `search`, `category`, `date_from`, `date_to`, `city`, `limit`, `mine`.
`POST /api/events/recommend` — runs the hybrid recommender with user context.
`GET /api/events/{id}` — single event.
`POST /api/events` — create a new event (auth required).
`DELETE /api/events/{id}` — delete own event (auth required).

**`python_backend/routes/auth.py`**
`POST /api/auth/register` — create account, return JWT.
`POST /api/auth/login` — verify credentials, return JWT.
`GET /api/auth/me` — return current user profile from token.

**`python_backend/routes/bookings.py`**
`GET /api/bookings` — list all bookings for the authenticated user (with event data joined).
`POST /api/bookings` — create a confirmed booking.
`PATCH /api/bookings/{id}/cancel` — cancel a booking.

**`python_backend/routes/interactions.py`**
`POST /api/interactions` — records a behavioural signal. Pre-computes the `weight` value based on action type and stores it for the recommender to read later.

### Frontend

**`client/src/App.tsx`**
Root component. Sets up the `QueryClientProvider` (TanStack Query), `AuthProvider`, and the Wouter router with all page routes.

**`client/src/pages/Home.tsx`**
The main discovery page. Contains the search bar, category selector, filter sheet (date range + city), and the event grid. Shows AI recommendations when no filters are active; switches to search results when filters are applied. Active filters show as dismissible chips.

**`client/src/pages/EventDetails.tsx`**
Full-page view of a single event. Shows image, description, date, location, price, capacity. Contains the booking button (opens `BookingDialog`).

**`client/src/pages/Profile.tsx`**
Shows the authenticated user's confirmed bookings and their own created events. Allows deleting events they created.

**`client/src/pages/Calendar.tsx`**
Visualises the user's time commitments — both booked public events and personal calendar entries — in a calendar/timeline view.

**`client/src/pages/CreateEvent.tsx`**
A form for authenticated users to publish a new event. On submission, creates the event via the API and navigates to its detail page.

**`client/src/components/EventCard.tsx`**
The reusable card component used in the grid. Displays the event image (with `onError` fallback to a category gradient), title, date, location, price, and a match score badge when shown in recommendation mode.

**`client/src/hooks/use-events.ts`**
All data-fetching logic for events. Exports:
- `useEvents(filters, limit)` — searches/filters events
- `useRecommendEvents(busySlots)` — calls the recommend endpoint with user location + calendar
- `useCreateEvent`, `useDeleteEvent` — mutations
- `useBookings`, `useCreateBooking`, `useCancelBooking` — booking mutations
- `useTrackInteraction` — fire-and-forget signal tracker
- `useDebouncedValue` — debounce helper for search input

**`client/src/hooks/use-auth.ts`**
Manages auth state globally. Stores the JWT in `localStorage`. Exports `isAuthenticated`, `user`, `login()`, `logout()`, `register()`.

---

## The Recommendation System — In Full Detail

### How It Is Triggered

When the home page loads with no search or filter active, the frontend calls `POST /api/events/recommend`. It sends:

```json
{
  "userLat": 55.7558,
  "userLon": 37.6176,
  "busySlots": [
    { "start": "2026-05-10T14:00:00", "end": "2026-05-10T16:00:00" }
  ]
}
```

The user's coordinates come from the browser Geolocation API (reverse-geocoded once per session via Nominatim and cached in `sessionStorage`). The busy slots are the union of the user's confirmed bookings and personal calendar entries — sent so the recommender can avoid suggesting events that clash with existing commitments.

---

### Step 1 — Candidate Selection

Before scoring anything, the backend narrows 208 events down to a **candidate pool of at most 300**.

- **User has history** (bookings or clicks): builds a "taste profile" — the mean vector of all events the user has interacted with — then runs a **pgvector HNSW ANN query** using the `<=>` cosine distance operator. This returns the 300 semantically closest events in sub-millisecond time without scanning all rows.

- **Cold start** (new user, no interaction data): falls back to the 300 next upcoming events sorted by `start_time`.

---

### Step 2 — Layer 1: Content-Based Filtering

**Weight: 30% (50% during cold start)**

**Files:** `embeddings.py`, `recommender.py → get_content_based_scores()`

Each event has a 384-dimensional vector stored in the `events.embedding` column (`vector(384)` type via pgvector). These are produced by the `BAAI/bge-small-en-v1.5` model running via `fastembed` using ONNX (no PyTorch dependency). The text that gets encoded per event:

```
"title  category  description[:80]  location"
```

At startup, a background thread loads all stored vectors into an in-memory Python dict (`_cache: Dict[int, np.ndarray]`). Any events without vectors get computed and persisted in batches of 64.

**Scoring process:**

1. Collect all events the user has booked or clicked — look up their vectors from `_cache`
2. Average those vectors → `user_profile` (shape: `1 × 384`)
3. Stack vectors for all candidate events → matrix `n × 384`
4. `cosine_similarity(user_profile, matrix)` → a score in `[0, 1]` per event
5. Events not yet in cache receive a neutral `0.5`

Events that are semantically similar to what the user has engaged with before float to the top.

---

### Step 3 — Layer 2: Collaborative Filtering

**Weight: 40% (only when enough interaction data exists)**

**File:** `recommender.py → get_collaborative_scores()`

This layer answers "what do users with similar tastes to yours like?" — learning from the entire platform's behaviour, not just one user's history.

**Signal weights:**

| Action | Weight | Rationale |
|---|---|---|
| Booking confirmed | 1.0 | Strongest — committed attendance |
| Click on event | 0.5 | Clear interest |
| View event details | 0.3 | Passive exposure |
| Search query | 0.2 | Topical interest, no specific event |

These are stored in the `user_interactions` table and collected automatically as users browse.

**Algorithm — TruncatedSVD on a sparse interaction matrix:**

1. All signals across all users are assembled into a user × event matrix `R` (sparse CSR format via `scipy.sparse`)
2. `TruncatedSVD(n_components=15)` from scikit-learn factorises `R` into:
   - `U` → `(n_users × 15)` — latent user preference vectors
   - `Vt` → `(15 × n_events)` — latent event feature vectors
3. For the requesting user, look up their row in `U` to get `user_vec` (a 15-number latent taste vector)
4. Score each candidate event: `dot(user_vec, Vt[:, event_col])` → raw score, clipped to `[0, 1]`

This is mathematically equivalent to what libraries like `implicit` do (SVD on implicit feedback), but implemented directly with NumPy/scipy/sklearn — no external recommendation library needed.

**Graceful fallback:** If there are fewer than 3 interaction records system-wide, this layer returns an empty dict and is excluded from the blend entirely.

---

### Step 4 — Layer 3a: Location Scoring

**Weight: 15%**

**File:** `recommender.py → get_location_scores()`

Uses the **Haversine formula** to compute the real-world distance in km between the user's coordinates and each event's venue coordinates:

```
a = sin²(Δlat/2) + cos(lat1) · cos(lat2) · sin²(Δlon/2)
distance = 2R · arcsin(√a)      where R = 6371 km
```

Distance bands → score:

| Distance | Score | Meaning |
|---|---|---|
| ≤ 30 km | 1.0 | Strongly local |
| 30–100 km | 0.7 | Nearby |
| 100–300 km | 0.4 | Same region |
| > 300 km | 0.1 | Far away |
| No coordinates | 0.5 | Neutral |

Event coordinates come from two sources: real venue lat/lon from the KudaGo API (stored at import time), or city-centre coordinates with a small random jitter applied for events with no specific venue address.

---

### Step 5 — Layer 3b: Calendar Availability Scoring

**Weight: 15%**

**File:** `recommender.py → get_availability_scores()`

The frontend sends `busySlots` — the time windows of all the user's confirmed bookings and personal calendar entries. For each candidate event, a simple overlap check runs:

```
conflicted = (event_start < slot_end) AND (event_end > slot_start)
```

- No conflict → score `1.0`
- Any conflict → score `0.1` (not zero — the event is still shown but deprioritised)

---

### Step 6 — Blending the Final Score

```
With collaborative data (enough platform interaction history):
  hybrid = 0.30 × content_score
         + 0.40 × collaborative_score
         + 0.15 × location_score
         + 0.15 × availability_score

Cold start (new user / insufficient data for collaborative):
  hybrid = 0.50 × content_score
         + 0.25 × location_score
         + 0.25 × availability_score
```

Events are sorted by `hybrid` descending. The top 50 are returned. The `matchScore` field sent to the frontend is `round(hybrid × 100, 1)` — displayed as a percentage badge on each card. Already-booked events are always excluded from the output.

---

### Complete Data Flow

```
Browser
  └─ POST /api/events/recommend  { userLat, userLon, busySlots }
        │
        ▼
  Candidate selection
  ├─ Has user history? → pgvector HNSW ANN search (top 300 by cosine distance)
  └─ No history?       → 300 next upcoming events by start_time
        │
        ├─► Layer 1: fastembed cosine similarity       (content-based, 30%/50%)
        ├─► Layer 2: TruncatedSVD dot product          (collaborative,     40%)
        ├─► Layer 3a: Haversine distance bands         (location,          15%)
        └─► Layer 3b: Calendar overlap check           (availability,      15%)
        │
        ▼
  Weighted blend → sort descending → top 50 → JSON response → event cards
```

---

## Data Pipeline

```
KudaGo public API
  └─ scripts/fetch_kudago.py
       ├─ Calls /events/ endpoint without lang=en (Russian API has real future dates)
       ├─ Filters: only events with start_time >= May 1 2026
       ├─ Strips HTML from body_text, maps category slugs, fixes broken image URLs
       └─ Writes data/kudago_events.csv  (208 events across 4 Russian cities)

  └─ scripts/import_kudago.py
       ├─ Clears old events from DB
       └─ Bulk-inserts from CSV in batches of 500

At backend startup:
  └─ Background thread 1: embeddings.compute_and_persist()
       └─ BAAI/bge-small-en-v1.5 via fastembed → 384-d vectors → events.embedding
  └─ Background thread 2: geocoding.geocode_missing_events()
       └─ Nominatim (OSM) → lat/lon → events.latitude, events.longitude
```

---

## Search Algorithm

`GET /api/events?search=Moscow&date_from=2026-05-01&city=Saint+Petersburg`

**Search** scans four fields with PostgreSQL `ILIKE` and ranks by relevance:

| Match type | Score |
|---|---|
| Exact title match | 100 |
| Title starts with term | 50 |
| Title contains term | 20 |
| Location contains term | 10 |
| Description contains term | 5 |
| Category matches | 2 |

A GIN trigram index on `events.title` (created at startup) makes ILIKE searches fast without a full sequential scan.

**Filters** applied before search ranking:
- `date_from` / `date_to` — `WHERE start_time BETWEEN ...`
- `city` — `WHERE location ILIKE '%city%'`
- `category` — `WHERE category = '...'`

---

## Authentication Flow

```
1. User submits email + password to POST /api/auth/register or /login
2. Backend hashes password with bcrypt (12 rounds) or verifies it
3. Signs a JWT: { sub: user_uuid, iat: now, exp: now + 7 days }
4. Frontend stores token in localStorage
5. Every subsequent API call: Authorization: Bearer <token>
6. Backend reads header → jose.jwt.decode() → extracts user_uuid
7. Protected routes (create event, booking, interactions) raise HTTP 401 if token missing/invalid
```
