"""
CSV → Database Import Script
=============================
How it works, step by step:

STEP 1 – Read the CSV
    Python's built-in `csv.DictReader` turns each row into a dict
    keyed by the column headers from the first line of the file.

STEP 2 – Clean the HTML
    The `body_text` column contains raw HTML (<p>, <a href=...>, etc).
    We strip all tags with a regular expression so we only keep the words.

STEP 3 – Map categories
    KudaGo uses slugs like "concert", "art-centers", "sport".
    We check which slug appears in the categories/tags and return
    one of our 11 platform categories.

STEP 4 – Extract the price
    Prices are Russian strings like "от 1000 рублей".
    We pull the first run of digits with a regex.

STEP 5 – Generate event dates
    The CSV has no dates (it's an archive).
    We spread events randomly over the next 180 days so the site
    looks live.  Change the range if you want a different window.

STEP 6 – Bulk INSERT
    We write every row to PostgreSQL using psycopg2.
    We commit in batches of 500 rows so a crash doesn't lose everything.

Run it from the project root:
    python3 scripts/import_csv.py
"""

import csv
import re
import os
import random
from datetime import datetime, timedelta
import psycopg2

# ── Configuration ──────────────────────────────────────────────────────────
CSV_PATH = "attached_assets/kudago_events.csv"
DEFAULT_LOCATION = "St. Petersburg"   # every event from this dataset is in SPb
DATE_WINDOW_DAYS = 180                # spread events over the next 6 months
BATCH_SIZE = 500                      # commit to DB every N rows
# ───────────────────────────────────────────────────────────────────────────


# STEP 2 – strip HTML tags and collapse whitespace
def clean_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)       # remove <tag ...>
    text = re.sub(r"&[a-z]+;", " ", text)       # remove &nbsp; etc.
    text = re.sub(r"\s+", " ", text).strip()
    return text[:2000]                           # cap at 2 000 chars


# STEP 3 – map KudaGo category slugs → our platform categories
CATEGORY_MAP = [
    # (list of substrings to look for,  our category label)
    (["concert", "music", "jazz", "rock", "electronic"],          "Music"),
    (["theatre", "ballet", "musical", "spectacle", "opera"],      "Art"),
    (["exhibition", "gallery", "art-center", "art-centers"],      "Art"),
    (["sport", "fitness", "yoga", "running", "trail", "gym"],     "Sports"),
    (["business", "startup", "conference", "forum"],              "Business"),
    (["workshop", "course", "lecture", "education", "academy"],   "Workshop"),
    (["food", "gastro", "restaurant", "cafe", "culinary"],        "Food"),
    (["party", "festival", "nightclub", "rave", "club"],          "Party"),
    (["tour", "excursion", "walk", "quest"],                      "Meetup"),
    (["tech", "digital", "it", "hackathon"],                      "Tech"),
]

def map_category(categories: str, tags: str, title: str) -> str:
    # combine all text into one lowercase string for matching
    combined = f"{categories} {tags} {title}".lower()
    for keywords, label in CATEGORY_MAP:
        if any(kw in combined for kw in keywords):
            return label
    return "Other"


# STEP 4 – extract the first integer from a price string
def parse_price(price_str: str, is_free_str: str) -> int:
    if str(is_free_str).strip().lower() in ("true", "1", "yes"):
        return 0
    match = re.search(r"\d+", price_str or "")
    return int(match.group()) if match else 0


# STEP 5 – generate a random future datetime
def random_future_date() -> tuple[datetime, datetime]:
    days   = random.randint(1, DATE_WINDOW_DAYS)
    hour   = random.randint(9, 21)
    length = random.randint(1, 4)          # event length in hours
    start  = datetime.now().replace(minute=0, second=0, microsecond=0) \
             + timedelta(days=days, hours=hour)
    end    = start + timedelta(hours=length)
    return start, end


# ── Main import ─────────────────────────────────────────────────────────────
def main():
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur  = conn.cursor()

    inserted = 0
    skipped  = 0

    with open(CSV_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            title = row["title"].strip()
            if not title:
                skipped += 1
                continue

            # STEP 2 – clean description
            description = row["description"]
    
            

            # STEP 3 – category
            category = row["category"]

           # STEP 4 – price
            price = row["price"]

            # cap price at something sensible (avoid "25000 rubles" outliers)
            #price = min(price, 5000)

            # STEP 5 – dates
            start = row["start_time"]
            end = row["end_time"]

            # image: only keep full http URLs
            image_url = row["image_url"].strip() if row["image_url"] else None
            if image_url and not image_url.startswith("http"):
                image_url = None

            location = row["location"]
            capacity = row["capacity"]
            longitude = row["longitude"]
            latitude = row["latitude"]
            # STEP 6 – INSERT
            cur.execute(
                """
                INSERT INTO events
                    (title, description, start_time, end_time,
                     location, category, image_url, price,
                     capacity, longitude, latitude, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)
                """,
                (
                    title[:500],
                    description,
                    start,
                    end,
                    location,
                    category,
                    image_url,
                    price,
                    capacity,
                    longitude,
                    latitude,
                ),
            )
            inserted += 1

            # commit in batches so progress is saved incrementally
            if inserted % BATCH_SIZE == 0:
                conn.commit()
                print(f"  ✓ {inserted} events inserted…")

    conn.commit()
    cur.close()
    conn.close()
    print(f"\nDone!  Inserted {inserted} events, skipped {skipped} blank rows.")


if __name__ == "__main__":
    main()
