"""
fetch_kudago.py
---------------
Fetches events from the KudaGo public API (kudago.com/public-api/v1.4/)
and writes them to data/kudago_events.csv, ready to import into the
Sick Events platform.

Fields requested from KudaGo (only what our Event model needs):
  title, body_text, dates, place, categories, images, price, is_free

Output CSV columns:
  title, description, start_time, end_time, location,
  category, image_url, price, capacity, latitude, longitude

Date strategy
--------------
KudaGo has very few events pre-scheduled for 2026.  We pull from the
full catalogue and redistribute start/end times uniformly across
Apr 13 – Dec 31 2026, preserving each event's original duration
(capped at 30 days).

Location strategy
------------------
Primary city: Moscow (~60%).
Secondary Russian cities: Saint Petersburg, Yekaterinburg, Kazan,
Nizhny Novgorod, Krasnodar — each supplies ~150-250 events.

For events with a KudaGo venue and coordinates we use those directly.
For city-wide events with no venue we place them within a jitter radius
of the city centre.

Usage
------
    python scripts/fetch_kudago.py

Writes intermediate results after each city so a timeout still
produces a usable CSV.
"""

import csv
import math
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

API_BASE   = "https://kudago.com/public-api/v1.4"
TARGET     = 3100
PAGE_SIZE  = 100
SLEEP      = 0.0          # KudaGo public API has no strict rate limit
OUTPUT_DIR = Path("data")
OUTPUT_CSV = OUTPUT_DIR / "kudago_events.csv"

# Date window: Apr 13 2026 → Dec 31 2026 (UTC)
WIN_START = datetime(2026, 4, 13, tzinfo=timezone.utc)
WIN_END   = datetime(2026, 12, 31, 20, 0, 0, tzinfo=timezone.utc)
WIN_SECS  = int((WIN_END - WIN_START).total_seconds())

# (slug, display_name, centre_lat, centre_lon, jitter_km, city_target)
CITIES = [
    ("msk", "Moscow",            55.7558,  37.6176, 45, 1900),
    ("spb", "Saint Petersburg",  59.9311,  30.3609, 20,  300),
    ("ekb", "Yekaterinburg",     56.8389,  60.6057, 15,  200),
    ("kzn", "Kazan",             55.7887,  49.1221, 15,  200),
    ("nnv", "Nizhny Novgorod",   56.3269,  44.0059, 15,  200),
    ("krd", "Krasnodar",         45.0448,  38.9760, 15,  200),
    ("ekb", "Yekaterinburg",     56.8389,  60.6057, 15,  100),  # top-up if needed
]

# KudaGo category slug → friendly English name
CATEGORY_MAP = {
    "concert":       "Concerts",
    "exhibition":    "Exhibitions",
    "festival":      "Festivals",
    "theater":       "Theater",
    "cinema":        "Movies",
    "education":     "Education",
    "kids":          "Kids",
    "party":         "Parties",
    "sport":         "Sports",
    "tour":          "Tours",
    "quest":         "Quests",
    "business-events": "Business",
    "entertainment": "Entertainment",
    "holiday":       "Festivals",
    "social-activity": "Charity",
    "recreation":    "Recreation",
    "fashion":       "Fashion",
    "photo":         "Photography",
    "shopping":      "Shopping",
    "stock":         "Promotions",
    "yarmarki-razvlecheniya-yarmarki": "Fair",
    "other":         "Other",
}

CAPACITY_RANGES = {
    "Concerts":      (300,  8000),
    "Festivals":     (1000, 30000),
    "Exhibitions":   (50,   500),
    "Theater":       (80,   900),
    "Movies":        (50,   300),
    "Education":     (20,   200),
    "Kids":          (50,   500),
    "Parties":       (100,  1500),
    "Sports":        (200,  60000),
    "Tours":         (10,   50),
    "Quests":        (4,    20),
    "Business":      (30,   500),
    "Entertainment": (50,   2000),
    "Charity":       (50,   500),
    "Recreation":    (50,   1000),
    "Fashion":       (100,  1000),
    "Photography":   (30,   300),
    "Shopping":      (200,  5000),
    "Fair":          (500,  10000),
    "Promotions":    (50,   500),
    "Other":         (30,   500),
}

COLUMNS = [
    "title", "description", "start_time", "end_time",
    "location", "category", "image_url", "price",
    "capacity", "latitude", "longitude",
]

# ---------------------------------------------------------------------------
# HTML stripping
# ---------------------------------------------------------------------------

class _MLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.fed = []
    def handle_data(self, d):
        self.fed.append(d)
    def get_data(self):
        return " ".join(self.fed)

def strip_html(html: str) -> str:
    if not html:
        return ""
    s = _MLStripper()
    s.feed(html)
    return re.sub(r"\s+", " ", s.get_data()).strip()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_price(price_str, is_free: bool) -> int:
    if is_free:
        return 0
    nums = re.findall(r"\d+", str(price_str or "").replace(" ", ""))
    return int(nums[0]) if nums else 0

def jitter(lat: float, lon: float, radius_km: float):
    r_lat = radius_km / 111.0
    r_lon = radius_km / (111.0 * math.cos(math.radians(lat)))
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0, 1) ** 0.5
    return (round(lat + d * r_lat * math.sin(a), 6),
            round(lon + d * r_lon * math.cos(a), 6))

def redate(original_duration_s: int):
    dur = min(abs(original_duration_s), 30 * 86400)
    if dur < 3600:
        dur = 7200
    offset = random.randint(0, max(0, WIN_SECS - dur))
    start  = WIN_START + timedelta(seconds=offset)
    end    = start + timedelta(seconds=dur)
    fmt    = "%Y-%m-%dT%H:%M:%S"
    return start.strftime(fmt), end.strftime(fmt)

# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SickEvents/1.0 (data-import)"})

def fetch_page(slug: str, page: int) -> dict:
    params = {
        "location":  slug,
        "page":      page,
        "page_size": PAGE_SIZE,
        "expand":    "place",
        "fields":    "title,body_text,dates,place,categories,images,price,is_free",
        "lang":      "en",
    }
    for attempt in range(4):
        try:
            r = SESSION.get(f"{API_BASE}/events/", params=params, timeout=20)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as exc:
            wait = 2 ** attempt
            print(f"\n  [retry {attempt+1}] {exc} — waiting {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"Page {page} for {slug} failed after 4 retries")

# ---------------------------------------------------------------------------
# Row builder
# ---------------------------------------------------------------------------

def build_row(ev: dict, city_name: str, clat: float, clon: float, jkm: float):
    title = (ev.get("title") or "").strip()
    if not title:
        return None

    desc = strip_html(ev.get("body_text") or "")
    if len(desc) < 20:
        return None

    dates = ev.get("dates") or []
    if not dates:
        return None
    d0 = dates[0]
    start_ts = d0.get("start") or 0
    end_ts   = d0.get("end") or 0
    if start_ts <= 0:
        return None

    dur = max(0, (end_ts or start_ts + 7200) - start_ts)
    start_str, end_str = redate(dur)

    cats     = ev.get("categories") or []
    cat_slug = cats[0] if cats else "other"
    category = CATEGORY_MAP.get(cat_slug, "Other")

    images    = ev.get("images") or []
    image_url = images[0].get("image") if images else ""

    price = parse_price(ev.get("price"), ev.get("is_free", False))

    lo, hi   = CAPACITY_RANGES.get(category, (50, 500))
    capacity = random.randint(lo, hi)

    place  = ev.get("place") or {}
    coords = place.get("coords") or {}
    if coords.get("lat") and coords.get("lon"):
        lat  = round(float(coords["lat"]), 6)
        lon  = round(float(coords["lon"]), 6)
        v    = place.get("address") or place.get("title") or ""
        loc  = f"{v}, {city_name}" if v else city_name
    else:
        lat, lon = jitter(clat, clon, jkm)
        loc = city_name

    return {
        "title":       title,
        "description": desc,
        "start_time":  start_str,
        "end_time":    end_str,
        "location":    loc,
        "category":    category,
        "image_url":   image_url or "",
        "price":       price,
        "capacity":    capacity,
        "latitude":    lat,
        "longitude":   lon,
    }

# ---------------------------------------------------------------------------
# CSV writer (incremental — called after each city)
# ---------------------------------------------------------------------------

_header_written = False

def append_rows_to_csv(new_rows: list[dict]) -> None:
    global _header_written
    OUTPUT_DIR.mkdir(exist_ok=True)
    mode = "w" if not _header_written else "a"
    with OUTPUT_CSV.open(mode, newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        if not _header_written:
            writer.writeheader()
            _header_written = True
        writer.writerows(new_rows)

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    all_rows = []
    seen     = set()

    print(f"Target: {TARGET} events  |  Output: {OUTPUT_CSV}\n")

    # Clear any previous output
    if OUTPUT_CSV.exists():
        OUTPUT_CSV.unlink()
    global _header_written
    _header_written = False

    for slug, city_name, clat, clon, jkm, city_target in CITIES:
        if len(all_rows) >= TARGET:
            break

        remaining    = TARGET - len(all_rows)
        city_target  = min(city_target, remaining)
        city_rows    = []
        empty_pages  = 0

        print(f"→ {city_name} ({slug})  target={city_target}")

        page = 1
        while len(city_rows) < city_target:
            data   = fetch_page(slug, page)
            events = data.get("results") or []
            if not events:
                break

            added = 0
            for ev in events:
                row = build_row(ev, city_name, clat, clon, jkm)
                if row is None:
                    continue
                key = (row["title"].lower()[:60], row["category"])
                if key in seen:
                    continue
                seen.add(key)
                city_rows.append(row)
                added += 1
                if len(city_rows) >= city_target:
                    break

            total_pages = math.ceil((data.get("count") or 1) / PAGE_SIZE)
            print(f"  page {page:3}/{total_pages}  +{added:3}  "
                  f"city={len(city_rows)}  total={len(all_rows)+len(city_rows)}")

            if added == 0:
                empty_pages += 1
                if empty_pages >= 3:
                    print(f"  → 3 empty pages, moving to next city")
                    break
            else:
                empty_pages = 0

            if page >= total_pages or not data.get("next"):
                break
            page += 1
            if SLEEP > 0:
                time.sleep(SLEEP)

        # Write this city's rows immediately → safe against timeout
        if city_rows:
            random.shuffle(city_rows)
            append_rows_to_csv(city_rows)
            all_rows.extend(city_rows)
            print(f"  ✓ {city_name}: {len(city_rows)} events  "
                  f"(running total: {len(all_rows)})\n")

    print(f"\n{'='*50}")
    print(f"✓ Total: {len(all_rows)} events → {OUTPUT_CSV}")

    from collections import Counter
    cats   = Counter(r["category"] for r in all_rows)
    cities = Counter(
        r["location"].split(",")[-1].strip()
        if "," in r["location"] else r["location"]
        for r in all_rows
    )
    print("\nBy category:")
    for cat, n in cats.most_common():
        print(f"  {cat:22} {n:>5}")
    print("\nBy city (approx):")
    for city, n in cities.most_common(10):
        print(f"  {city:28} {n:>5}")


if __name__ == "__main__":
    random.seed(42)
    main()
