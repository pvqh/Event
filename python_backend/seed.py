"""Seed the database with sample events if empty."""
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from python_backend.models import Event


SAMPLE_EVENTS = [
    {
        "title": "Neon Cyber-Punk Rave",
        "description": "An immersive underground rave experience with top techno DJs, light shows, and heavy bass that'll shake your soul.",
        "category": "Music",
        "location": "Warehouse 42, Industrial District",
        "price": 50,
        "capacity": 500,
        "image_url": "https://images.unsplash.com/photo-1574169208507-84376144848b?auto=format&fit=crop&q=80",
        "days_from_now": 2,
        "duration_hours": 4,
    },
    {
        "title": "AI & The Future of Art",
        "description": "A hands-on workshop exploring how generative AI is transforming the creative landscape. Build your own AI art piece.",
        "category": "Workshop",
        "location": "Tech Hub, Downtown",
        "price": 20,
        "capacity": 50,
        "image_url": "https://images.unsplash.com/photo-1620712943543-bcc4688e7485?auto=format&fit=crop&q=80",
        "days_from_now": 5,
        "duration_hours": 2,
    },
    {
        "title": "Midnight Jazz Club",
        "description": "Smooth jazz, handcrafted cocktails, and late-night vibes at the iconic Blue Note venue.",
        "category": "Music",
        "location": "The Blue Note",
        "price": 35,
        "capacity": 100,
        "image_url": "https://images.unsplash.com/photo-1511192336575-5a79af67a629?auto=format&fit=crop&q=80",
        "days_from_now": 1,
        "duration_hours": 3,
    },
    {
        "title": "Startup Networking Mixer",
        "description": "Meet the founders, investors, and VCs shaping the future of tech. Pitch your idea or just connect.",
        "category": "Business",
        "location": "Innovation Center",
        "price": 0,
        "capacity": 200,
        "image_url": "https://images.unsplash.com/photo-1515187029135-18ee286d815b?auto=format&fit=crop&q=80",
        "days_from_now": 7,
        "duration_hours": 2,
    },
    {
        "title": "Street Food Festival",
        "description": "50+ vendors from around the world. Tacos, ramen, jerk chicken, gelato, and more. Pure food bliss.",
        "category": "Food",
        "location": "City Park Main Stage",
        "price": 5,
        "capacity": 1000,
        "image_url": "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&q=80",
        "days_from_now": 3,
        "duration_hours": 6,
    },
    {
        "title": "Yoga & Mindfulness Retreat",
        "description": "A full-day immersive experience with guided yoga, breathwork, meditation, and wholesome plant-based meals.",
        "category": "Sports",
        "location": "Zen Garden Retreat, Hills",
        "price": 80,
        "capacity": 30,
        "image_url": "https://images.unsplash.com/photo-1506126613408-eca07ce68773?auto=format&fit=crop&q=80",
        "days_from_now": 10,
        "duration_hours": 8,
    },
    {
        "title": "Digital Art Exhibition",
        "description": "Showcasing 30 emerging digital artists. Interactive installations, NFT drops, and live digital painting sessions.",
        "category": "Art",
        "location": "Gallery Z, Arts Quarter",
        "price": 15,
        "capacity": 150,
        "image_url": "https://images.unsplash.com/photo-1561214115-f2f134cc4912?auto=format&fit=crop&q=80",
        "days_from_now": 4,
        "duration_hours": 5,
    },
    {
        "title": "Web3 Hackathon 2026",
        "description": "48-hour build sprint. Build the next killer dApp, win $10k in prizes, and get mentored by industry legends.",
        "category": "Tech",
        "location": "MetaSpace Co-Working, Innovation Hub",
        "price": 0,
        "capacity": 100,
        "image_url": "https://images.unsplash.com/photo-1504384764586-bb4cdc1707b0?auto=format&fit=crop&q=80",
        "days_from_now": 14,
        "duration_hours": 48,
    },
]


def seed_events(db: Session):
    count = db.query(Event).count()
    if count > 0:
        return

    now = datetime.now(timezone.utc)
    for data in SAMPLE_EVENTS:
        start = now + timedelta(days=data["days_from_now"])
        end = start + timedelta(hours=data["duration_hours"])
        event = Event(
            title=data["title"],
            description=data["description"],
            category=data["category"],
            location=data["location"],
            price=data["price"],
            capacity=data["capacity"],
            image_url=data["image_url"],
            start_time=start,
            end_time=end,
        )
        db.add(event)

    db.commit()
    print(f"[Seed] Inserted {len(SAMPLE_EVENTS)} events")
