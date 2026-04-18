"""
Geographic coordinate resolution for events.

Uses Nominatim (OpenStreetMap) to geocode unique location strings and
stores the resulting lat/lon on every matching event row.

Why deduplicate?
  Almost all events share the same city string (e.g. "St. Petersburg"),
  so we only need to call the API once per unique location rather than
  once per event.  This brings 5 419 API calls down to ~11.

Rate limit: Nominatim's free tier allows 1 request/second.
  We wait 1.1 s between calls to stay comfortably under the limit.
"""

import time
import logging
import requests
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "SickEvents/1.0 (event-discovery-app)"}
RATE_LIMIT_S = 1.1   # seconds between requests


def _geocode_location(location: str) -> Optional[Tuple[float, float]]:
    """
    Call Nominatim to resolve a location string to (latitude, longitude).
    Returns None if the location cannot be resolved.
    """
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": location, "format": "json", "limit": 1},
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if results:
            return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception as exc:
        logger.warning("[geo] Nominatim failed for %r: %s", location, exc)
    return None


def geocode_missing_events(db_session) -> None:
    """
    Find all events whose latitude is NULL, collect the unique location
    strings, geocode each one (respecting the 1-req/s rate limit), then
    bulk-update every event that shares that location string.

    Safe to call repeatedly — already-geocoded events are skipped.
    """
    from python_backend.models import Event

    missing = (
        db_session.query(Event.location)
        .filter(Event.latitude.is_(None))
        .distinct()
        .all()
    )

    if not missing:
        print("[geo] All events already have coordinates.", flush=True)
        return

    unique_locations = [row[0] for row in missing]
    print(
        f"[geo] Geocoding {len(unique_locations)} unique location string(s) …",
        flush=True,
    )

    resolved = 0
    failed = 0

    for location in unique_locations:
        coords = _geocode_location(location)
        if coords:
            lat, lon = coords
            updated = (
                db_session.query(Event)
                .filter(Event.location == location, Event.latitude.is_(None))
                .update({"latitude": lat, "longitude": lon})
            )
            db_session.commit()
            print(
                f"[geo] '{location}' → ({lat:.4f}, {lon:.4f})  [{updated} events]",
                flush=True,
            )
            resolved += 1
        else:
            print(f"[geo] Could not resolve '{location}' — skipping.", flush=True)
            failed += 1

        time.sleep(RATE_LIMIT_S)

    print(
        f"[geo] Done. {resolved} resolved, {failed} failed.",
        flush=True,
    )
