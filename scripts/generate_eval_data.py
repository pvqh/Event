"""
Generate synthetic evaluation data for recommender system benchmarking.

Creates:
  - 5 000 synthetic events across 10 categories (rich descriptions for embeddings)
  - 100 test users  (email: test_user_NNN@eval.sick-events)
  - Realistic bookings + interactions derived from per-user taste profiles

Run once:
    python -m scripts.generate_eval_data

Re-running deletes existing eval data and regenerates from scratch.
"""

import os, sys, random, math
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from python_backend.models import Base, User, Event, Booking, UserInteraction
from python_backend.auth_utils import hash_password

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)

random.seed(42)

EVAL_SYSTEM_USER_ID = "eval_synthetic_system"

# ---------------------------------------------------------------------------
# Event catalogue — 10 categories × 500 events = 5 000 total
# ---------------------------------------------------------------------------

CATEGORIES = [
    "Concerts", "Exhibitions", "Theater", "Education",
    "Sports", "Business", "Entertainment", "Parties",
    "Recreation", "Tours",
]

VENUES = {
    "Concerts":      [
        "The Grand Hall", "Rooftop Arena", "Blue Note Club", "Echo Pavilion",
        "Neon Stage", "The Velvet Room", "Harbour Amphitheatre", "Studio Live",
        "The Warehouse", "Midnight Theatre",
    ],
    "Exhibitions":   [
        "City Gallery", "Museum of Modern Art", "The Loft Space", "Heritage Wing",
        "Open Studio", "The Foundry", "Glass Pavilion", "East Wing Gallery",
        "The Atelier", "White Cube Space",
    ],
    "Theater":       [
        "Royal Theater", "Black Box Stage", "The Amphitheater", "Studio 7",
        "Curtain Hall", "The Playhouse", "Fringe Venue", "The Pit",
        "Upstairs at the Crown", "The Studio Theatre",
    ],
    "Education":     [
        "Innovation Hub", "Tech Campus", "Community College", "The Learning Lab",
        "Workshop Center", "The Co-Working Space", "Maker Studio", "Digital Academy",
        "The Library", "Science Park",
    ],
    "Sports":        [
        "City Stadium", "Olympic Park", "Riverside Track", "The Arena",
        "Sports Complex", "Lakeside Velodrome", "Beachfront Courts", "The Pool",
        "High Altitude Training Camp", "Community Pitch",
    ],
    "Business":      [
        "Convention Center", "Downtown Towers", "The Boardroom", "Expo Hall",
        "Executive Club", "The Hub", "Incubator Space", "Chamber of Commerce",
        "Skyline Suite", "The Atrium",
    ],
    "Entertainment": [
        "Fun Zone", "Comedy Club", "The Showcase", "Variety House",
        "Central Stage", "The Laugh Factory", "Improv Lab", "The Birdcage",
        "Spotlight Theatre", "The Box",
    ],
    "Parties":       [
        "Warehouse 42", "The Rooftop", "Club Neon", "Villa Rosa",
        "The Underground", "Sky Deck", "The Vault", "Lighthouse Terrace",
        "Basement Bar", "The Penthouse",
    ],
    "Recreation":    [
        "Central Park", "Zen Gardens", "Mountain Trail", "Lakeside Retreat",
        "Forest Reserve", "The Botanical Garden", "Riverside Path", "Clifftop Walk",
        "The Meadows", "Canyon Ridge",
    ],
    "Tours":         [
        "Old Town Square", "Harbor Pier", "City Center", "Historic District",
        "Cultural Quarter", "The Market Quarter", "Artists' Village", "Cathedral Square",
        "The Waterfront", "Hilltop Fortress",
    ],
}

# 12 templates per category for more variety
TEMPLATES = {
    "Concerts": [
        ("{adj} Jazz & Blues Night #{n}",
         "An intimate evening of {adj2} jazz and soulful blues by world-class musicians. "
         "Smooth saxophones, resonant double bass, and vocals that leave you breathless. Craft cocktails served all night."),
        ("{adj} Electronic Music Festival #{n}",
         "A full night of {adj2} electronic beats, house music, and techno from underground DJs. "
         "Immersive light shows, laser installations, and a sound system that shakes the floor."),
        ("Live {adj} Classical Orchestra #{n}",
         "The city's finest orchestra performs {adj2} symphonies and concertos. "
         "Formal dress encouraged. Pre-show wine reception included."),
        ("{adj} Indie Rock Showcase #{n}",
         "Six {adj2} indie rock bands on one stage. Raw guitar riffs, tight drumming, and passionate vocals. "
         "Discover your next favourite band tonight."),
        ("{adj} Singer-Songwriter Night #{n}",
         "Acoustic and {adj2} performances from five talented singer-songwriters. "
         "Intimate venue, heartfelt lyrics, and music that stays with you for weeks."),
        ("Hip-Hop & R&B {adj} Showcase #{n}",
         "{adj2} hip-hop artists and R&B vocalists bring fire to the stage. "
         "Live beatboxing, freestyle battles, and smooth R&B to round out the night."),
        ("{adj} Folk & Roots Night #{n}",
         "An evening of {adj2} folk music, traditional roots, and storytelling through song. "
         "Acoustic instruments, harmonies, and the warmth of a community gathered around music."),
        ("{adj} Metal & Hard Rock Night #{n}",
         "Walls of {adj2} guitar distortion, thunderous drums, and operatic vocals. "
         "Three bands, one stage, zero mercy. Earplugs advised."),
        ("{adj} World Music Showcase #{n}",
         "Musicians from five continents perform {adj2} rhythms, melodies, and traditions. "
         "A sonic journey that crosses borders without a passport."),
        ("{adj} Reggae & Dub Session #{n}",
         "Laid-back {adj2} reggae grooves, deep bass dub lines, and conscious lyrics. "
         "Feel-good vibes from roots bands and a sound system built for bass."),
        ("{adj} Piano Recital #{n}",
         "A {adj2} solo piano recital spanning Romantic to contemporary repertoire. "
         "Intimate hall, perfect acoustics, and a performer at the peak of their powers."),
        ("{adj} Latin Music Night #{n}",
         "Salsa, cumbia, and bachata performed live by a {adj2} Latin orchestra. "
         "Dance floor open all night, lessons available before the show."),
    ],
    "Exhibitions": [
        ("{adj} Digital Art Exhibition #{n}",
         "Thirty {adj2} digital artists showcase interactive installations and generative art. "
         "Visitors can interact with and influence the works in real time."),
        ("{adj} Photography Show #{n}",
         "A curated collection of {adj2} photography exploring urban landscapes, human emotion, and natural beauty. "
         "Limited-edition prints available for purchase."),
        ("Contemporary {adj} Sculpture Garden #{n}",
         "{adj2} sculptors from around the world present large-scale works on the theme of identity. "
         "Guided tours available every hour."),
        ("{adj} Street Art Retrospective #{n}",
         "Celebrating a decade of {adj2} street art with canvases, murals, and live painting sessions. "
         "Several legendary muralists will be in attendance."),
        ("Emerging {adj} Artists Showcase #{n}",
         "Thirty {adj2} emerging artists from local art schools present their final collections. "
         "Bold, provocative, and deeply personal works."),
        ("{adj} Mixed-Media Installation #{n}",
         "An immersive {adj2} multi-sensory installation blending sound, light, scent, and texture. "
         "Each visitor has a unique 15-minute guided experience."),
        ("{adj} Textile & Fashion Exhibition #{n}",
         "A {adj2} survey of fashion design and textile art spanning five decades and four continents. "
         "Rare garments, living archives, and the stories behind every stitch."),
        ("{adj} Architectural Drawing Show #{n}",
         "Original blueprints, hand-drawn elevations, and {adj2} renderings from the city's most celebrated architects. "
         "A love letter to the built environment."),
        ("{adj} Video Art Screening #{n}",
         "A curated programme of {adj2} video art works from international artists. "
         "Experimental, challenging, and impossible to look away from."),
        ("{adj} Botanical Art Show #{n}",
         "Hyper-detailed {adj2} botanical illustrations, scientific drawings, and living plant installations. "
         "Where art and natural history converge."),
        ("{adj} Ceramic & Craft Fair #{n}",
         "Fifty ceramicists, woodworkers, and makers present their {adj2} work. "
         "Everything is for sale; every piece is handmade."),
        ("{adj} Print & Zine Festival #{n}",
         "A celebration of {adj2} print culture, independent publishing, and the handmade word. "
         "Risograph, letterpress, screen-printing demonstrations throughout the day."),
    ],
    "Theater": [
        ("{adj} Shakespeare in the Park #{n}",
         "An {adj2} outdoor performance of a timeless Shakespeare classic. "
         "Bring a blanket, a bottle of wine, and enjoy theatre under the stars."),
        ("{adj} Experimental Drama #{n}",
         "A provocative {adj2} original play exploring power, identity, and resistance. "
         "Contains strong themes and non-linear storytelling."),
        ("{adj} Improv Comedy Night #{n}",
         "The city's best {adj2} improv troupe take the stage with no script, no safety net, and endless laughs. "
         "Audience suggestions drive the entire show."),
        ("Classic {adj} Musical #{n}",
         "A beloved {adj2} musical brought to life with a full live orchestra, stunning costumes, and a cast of thirty."),
        ("{adj} One-Person Show #{n}",
         "An award-winning {adj2} solo performer takes the audience on a deeply personal journey through memory and redemption."),
        ("{adj} Children's Theatre Matinee #{n}",
         "A {adj2} interactive theatre experience for families. "
         "Kids are invited onto the stage and become part of the adventure."),
        ("{adj} Physical Theatre #{n}",
         "Boundary-pushing {adj2} physical theatre where the body is the text. "
         "No dialogue, no props — pure movement, breath, and presence."),
        ("{adj} Verbatim Play #{n}",
         "A {adj2} verbatim theatre production built entirely from recorded interviews. "
         "Real words, real stories, real consequences."),
        ("{adj} Devised Performance #{n}",
         "A {adj2} collaboratively created performance that blurs the line between theatre and lived experience. "
         "No fourth wall, no guarantees."),
        ("{adj} Opera Night #{n}",
         "A {adj2} operatic evening featuring two acts from the classical repertoire. "
         "Full orchestra in the pit, superlatives on the stage."),
        ("{adj} Puppet Theatre #{n}",
         "A darkly {adj2} puppet theatre show for adults. Grand guignol aesthetics, sharp wit, and strings attached."),
        ("{adj} Dance Drama #{n}",
         "A {adj2} dance-drama weaving contemporary movement with spoken word. "
         "The choreography tells what language cannot."),
    ],
    "Education": [
        ("{adj} AI & Machine Learning Workshop #{n}",
         "A hands-on {adj2} workshop for beginners and intermediates. "
         "Build your first neural network, learn prompt engineering, and explore real-world AI applications."),
        ("{adj} Creative Writing Masterclass #{n}",
         "A {adj2} intensive workshop led by a published author. "
         "Cover plot structure, character development, dialogue, and how to get your manuscript published."),
        ("{adj} Financial Literacy Seminar #{n}",
         "A practical {adj2} session covering personal budgeting, investing fundamentals, index funds, and long-term wealth building."),
        ("{adj} Web Development Bootcamp #{n}",
         "Learn {adj2} full-stack web development from scratch. "
         "HTML, CSS, JavaScript, React, and Node covered in an intensive day of hands-on coding."),
        ("{adj} Public Speaking & Confidence #{n}",
         "A {adj2} workshop that turns anxious speakers into confident communicators. "
         "Practice pitches, storytelling, and handling Q&A with expert coaches."),
        ("{adj} Data Science & Analytics #{n}",
         "A practical {adj2} session on Python for data science. "
         "Pandas, NumPy, data visualisation, and building your first predictive model."),
        ("{adj} UX & Product Design Workshop #{n}",
         "A {adj2} hands-on session covering user research, wireframing, prototyping, and usability testing. "
         "Industry designers share their real workflows."),
        ("{adj} Language Learning Intensive #{n}",
         "A {adj2} language immersion session using conversational methods, not textbooks. "
         "Progress in hours that would normally take weeks."),
        ("{adj} Philosophy Discussion Night #{n}",
         "A {adj2} structured discussion on a single philosophical question. "
         "No expertise required — just curiosity and a willingness to be wrong."),
        ("{adj} Photography Fundamentals #{n}",
         "A {adj2} workshop covering exposure, composition, and light. "
         "Bring your camera or phone; leave with better pictures than you arrived with."),
        ("{adj} Negotiation & Persuasion Skills #{n}",
         "A {adj2} practical workshop on negotiation tactics used by diplomats, lawyers, and sales professionals. "
         "Role-play exercises included."),
        ("{adj} Mindfulness & Stress Reduction #{n}",
         "A {adj2} evidence-based session on mindfulness, cognitive reframing, and stress regulation. "
         "Techniques backed by neuroscience, delivered accessibly."),
    ],
    "Sports": [
        ("{adj} Marathon & Half-Marathon #{n}",
         "A {adj2} city-wide running event with categories for all levels. "
         "Closed roads, cheering crowds, post-race medals, and a festival village at the finish."),
        ("{adj} Yoga & Mindfulness Retreat #{n}",
         "A full-day {adj2} immersive experience with guided yoga, breathwork, meditation, and plant-based meals."),
        ("{adj} CrossFit Open Competition #{n}",
         "Compete in {adj2} CrossFit workouts judged by certified coaches. "
         "All skill levels welcome. Prizes for top three in each category."),
        ("{adj} Swimming Championships #{n}",
         "City-level {adj2} competitive swimming across freestyle, backstroke, and butterfly. "
         "Open to amateur and club swimmers."),
        ("{adj} Cycling Sportive #{n}",
         "A scenic {adj2} 50km or 100km cycling route through the countryside. "
         "Timed segments, feed stations, and a post-ride feast at the finish."),
        ("{adj} Beach Volleyball Tournament #{n}",
         "A {adj2} doubles tournament on the city's best outdoor courts. "
         "Prizes, DJ, and cold drinks all day long."),
        ("{adj} 5-a-Side Football League #{n}",
         "A {adj2} competitive 5-a-side football tournament across eight teams. "
         "Refereed games, stats tracked, trophy at the final."),
        ("{adj} Boxing White-Collar Night #{n}",
         "Amateur boxers who've trained for 12 weeks step into the ring for their first {adj2} bout. "
         "Full crowd, licensed referees, charity fundraiser."),
        ("{adj} Padel Open #{n}",
         "A {adj2} open padel tournament at an indoor court complex. "
         "Singles and doubles categories. All racket sports experience welcome."),
        ("{adj} Archery & Target Sports Day #{n}",
         "A {adj2} beginner-friendly archery session led by national-level coaches. "
         "No experience needed; all equipment supplied."),
        ("{adj} Bouldering & Climbing Festival #{n}",
         "A {adj2} bouldering competition set on purpose-built walls. "
         "Problems for all grades, cash prizes for V7+, kids' section."),
        ("{adj} Rowing Head Race #{n}",
         "A {adj2} timed head-of-the-river race across club and novice categories. "
         "Stunning waterfront course, cheering spectators, post-race barbecue."),
    ],
    "Business": [
        ("{adj} Startup Pitch Night #{n}",
         "Ten {adj2} early-stage startups pitch to a panel of VCs and angels. "
         "Network with founders, investors, and operators shaping the next wave of tech."),
        ("{adj} Leadership Summit #{n}",
         "A {adj2} full-day conference with keynotes and workshops on modern leadership, "
         "organisational design, and building high-performance teams."),
        ("{adj} Product Management Conference #{n}",
         "Leading {adj2} product managers from top tech companies share frameworks, "
         "case studies, and hard-won lessons on building great products."),
        ("{adj} Founders Breakfast #{n}",
         "An intimate {adj2} morning gathering for early-stage founders. "
         "Structured networking, a short keynote, and honest conversation about building a company."),
        ("{adj} Marketing & Growth Summit #{n}",
         "A {adj2} day of talks and workshops on SEO, paid acquisition, content strategy, "
         "influencer marketing, and building a brand in 2026."),
        ("{adj} Investor Relations Workshop #{n}",
         "A {adj2} masterclass on how to raise your first round. "
         "Term sheets, cap tables, investor psychology, and how to tell your company story."),
        ("{adj} Ops & Scaling Workshop #{n}",
         "A {adj2} deep dive into the operational challenges of scaling a business: "
         "hiring, systems, delegation, metrics, and avoiding the chaos of hypergrowth."),
        ("{adj} Sales Masterclass #{n}",
         "A {adj2} intensive sales training session covering outbound, discovery, objection handling, "
         "and closing from practitioners who've built eight-figure pipelines."),
        ("{adj} Legal for Startups #{n}",
         "A {adj2} practical legal workshop for founders covering IP, employment contracts, "
         "GDPR, shareholder agreements, and when to get a lawyer."),
        ("{adj} Remote Work & Culture Summit #{n}",
         "Leaders from fully remote companies share how to build {adj2} culture, "
         "trust, and performance without an office."),
        ("{adj} Climate Tech Conference #{n}",
         "Founders, investors, and scientists converge to discuss {adj2} solutions at the "
         "intersection of technology and climate action."),
        ("{adj} Women in Business Breakfast #{n}",
         "An {adj2} gathering of senior women in business and startups. "
         "Panel discussion, structured networking, and honest conversation about parity and progress."),
    ],
    "Entertainment": [
        ("{adj} Stand-Up Comedy Gala #{n}",
         "Eight {adj2} comedians take the stage in a marathon night of laughter. "
         "From observational humour to dark comedy — something for every taste."),
        ("{adj} Magic & Illusion Show #{n}",
         "A world-class {adj2} illusionist performs close-up magic, grand illusions, and mind-reading "
         "that will leave you questioning reality."),
        ("{adj} Trivia Night Championship #{n}",
         "The city's biggest {adj2} pub quiz — 100 teams, 10 rounds, $500 cash prize. "
         "Books, pop culture, science, music, and sport."),
        ("{adj} Film Premiere & Q&A #{n}",
         "Exclusive {adj2} screening of an unreleased independent film followed by a live Q&A "
         "with the director and lead cast."),
        ("{adj} Escape Room Tournament #{n}",
         "Teams of four race through {adj2} custom-built escape rooms. "
         "Fastest cumulative time across three rooms takes the trophy."),
        ("{adj} Karaoke Battle #{n}",
         "No-holds-barred {adj2} karaoke competition. Three rounds, audience voting, "
         "and a cash prize for the most entertaining performance of the night."),
        ("{adj} Board Game Championship #{n}",
         "Strategy, luck, and bluffing collide in a {adj2} board game tournament. "
         "Classics and modern titles, beginners and veterans alike."),
        ("{adj} Drag Cabaret Night #{n}",
         "A dazzling {adj2} cabaret featuring the city's most celebrated drag performers. "
         "Lip-syncs, live vocals, comedy, and enough glamour to power a small city."),
        ("{adj} Roast & Comedy Dinner #{n}",
         "A {adj2} seated comedy dinner where comedians roast a celebrity guest. "
         "Black-tie optional, thick skin mandatory."),
        ("{adj} Open Mic Night #{n}",
         "The city's most {adj2} open mic — musicians, poets, comedians, and storytellers all welcome. "
         "Five-minute slots, maximum heart."),
        ("{adj} Retro Gaming Tournament #{n}",
         "A {adj2} nostalgic gaming event spanning arcade classics, 16-bit consoles, and N64. "
         "High scores tracked, prizes for top finishers across three eras."),
        ("{adj} Burlesque Show #{n}",
         "A {adj2} vintage-inspired burlesque evening. Feathers, sequins, wit, and artistry "
         "performed by the city's finest neo-burlesque troupe."),
    ],
    "Parties": [
        ("{adj} Rooftop Summer Party #{n}",
         "The city's hottest {adj2} rooftop party. Panoramic views, a top DJ lineup, open bar, "
         "and a crowd that knows how to have fun."),
        ("{adj} 90s Throwback Night #{n}",
         "All {adj2} 90s everything — the music, the fashion, the attitude. "
         "Dress up, sing along, and relive the decade that defined a generation."),
        ("{adj} Masquerade Ball #{n}",
         "An elegant {adj2} masked ball with a live orchestra, champagne, and a mystery to solve before midnight. "
         "Dress code: formal with a mask."),
        ("{adj} Beach Club Takeover #{n}",
         "A {adj2} full-day beach party with DJs, water sports, food stalls, and a sunset fire show. "
         "Wristband entry, limited capacity."),
        ("{adj} House Party Series #{n}",
         "An intimate {adj2} house party in a private villa. "
         "Curated guest list, excellent music, and a vibe you can't manufacture at a club."),
        ("{adj} New Year Countdown Bash #{n}",
         "The biggest {adj2} countdown party in the city. Multiple stages, a Michelin-starred buffet, "
         "and fireworks at midnight."),
        ("{adj} Jungle & Drum & Bass Night #{n}",
         "A {adj2} jungle and drum & bass rave in a cavernous warehouse. "
         "Dark lighting, loud sub-bass, and a crowd that lives for the drop."),
        ("{adj} Disco Fever Night #{n}",
         "A {adj2} disco extravaganza — mirror balls, polyester, and the greatest dance music ever made. "
         "Dress to impress; dance to forget."),
        ("{adj} Grime & UK Rap Rave #{n}",
         "Grimy bars, heavy 140 beats, and a lineup of {adj2} UK MCs who've been spitting fire since the scene began."),
        ("{adj} Boat Party #{n}",
         "A {adj2} three-hour cruise with a DJ, open deck, cocktails, and the city skyline sliding past. "
         "Boarding at sunset; returning when the music stops."),
        ("{adj} Garden Party #{n}",
         "A {adj2} day party in a private walled garden. "
         "Lawn games, artisan food vendors, a live jazz band, and Pimm's until dusk."),
        ("{adj} Silent Disco #{n}",
         "Three DJs, three channels, one room — all through wireless headphones. "
         "The {adj2} silent disco where you choose your own adventure."),
    ],
    "Recreation": [
        ("{adj} Hiking & Nature Walk #{n}",
         "A guided {adj2} hike through stunning countryside. Easy to moderate difficulty, "
         "led by a certified naturalist who points out local wildlife and geology."),
        ("{adj} Kayaking Day Trip #{n}",
         "A {adj2} full-day kayaking adventure on calm river waters. "
         "Equipment, safety briefing, and a riverside picnic included."),
        ("{adj} Rock Climbing Workshop #{n}",
         "Learn {adj2} indoor and outdoor rock climbing fundamentals. "
         "Professional instructors, all equipment provided, no experience required."),
        ("{adj} Wild Swimming & Foraging #{n}",
         "Combine {adj2} outdoor swimming in a natural lake with a guided foraging walk. "
         "Learn to identify edible plants, berries, and mushrooms safely."),
        ("{adj} Sunrise Meditation Walk #{n}",
         "A {adj2} guided meditative walk through the park at sunrise. "
         "Breathing exercises, gentle movement, and a shared tea ceremony at the end."),
        ("{adj} Stargazing Night #{n}",
         "A {adj2} astronomy session in a dark-sky reserve. "
         "Telescopes provided, expert astronomer guides, planets and constellations visible."),
        ("{adj} Canoe & Wild Camp #{n}",
         "A {adj2} overnight canoe expedition with wild camping on a river island. "
         "All gear provided, experience not required, memories guaranteed."),
        ("{adj} Coastal Walk & Swim #{n}",
         "A {adj2} guided coastal walk with optional sea swimming at three spots. "
         "Local guide, packed lunch, and afternoon tea at the end."),
        ("{adj} Birdwatching Dawn Outing #{n}",
         "Join an expert ornithologist for a {adj2} pre-dawn birdwatching session in prime habitat. "
         "Binoculars provided, species list guaranteed."),
        ("{adj} Slacklining & Parkour #{n}",
         "A {adj2} outdoor movement workshop covering slacklining balance, basic parkour vaults, "
         "and movement confidence. All levels welcome."),
        ("{adj} Orienteering Race #{n}",
         "A {adj2} competitive orienteering event through mixed terrain. "
         "Map, compass, and the will to finish. Solo and team categories."),
        ("{adj} Wild Flower Meadow Picnic #{n}",
         "A guided {adj2} botanical walk through a wildflower meadow followed by a curated seasonal picnic. "
         "Slow, beautiful, and restorative."),
    ],
    "Tours": [
        ("{adj} Historic City Walking Tour #{n}",
         "A {adj2} 3-hour walking tour through the city's most storied streets. "
         "Expert guide, hidden courtyards, forgotten histories, and architectural gems."),
        ("{adj} Food & Culture Tour #{n}",
         "Taste your way through {adj2} local markets, bakeries, and restaurants with a culinary historian as guide. "
         "Ten tastings included."),
        ("{adj} Street Art & Graffiti Tour #{n}",
         "Discover {adj2} city murals, commissioned artwork, and underground graffiti "
         "with an artist-turned-guide who knows every wall's story."),
        ("{adj} Sunset Boat Tour #{n}",
         "A {adj2} two-hour evening cruise along the waterfront. "
         "Prosecco on board, golden-hour views, and commentary on the city's maritime history."),
        ("{adj} Underground & Tunnels Tour #{n}",
         "Explore {adj2} hidden tunnels, crypts, and underground chambers beneath the city. "
         "Torch provided; not for the claustrophobic."),
        ("{adj} Night Photography Tour #{n}",
         "A {adj2} guided photography walk through the city at night. "
         "Tips on long exposure, light painting, and capturing the city's nocturnal soul."),
        ("{adj} Craft Beer & Brewery Tour #{n}",
         "Visit three {adj2} local breweries with guided tastings, a brewer Q&A, "
         "and a behind-the-scenes look at the fermentation process."),
        ("{adj} Literary Landmarks Tour #{n}",
         "A {adj2} walk through the city's literary history: the cafes, bedsits, and bookshops "
         "where famous works were written, argued over, and born."),
        ("{adj} Architecture & Brutalism Tour #{n}",
         "An {adj2} guided exploration of the city's most divisive buildings. "
         "Learn to love (or at least understand) brutalism, modernism, and post-war civic design."),
        ("{adj} Ghost & Dark History Tour #{n}",
         "A {adj2} after-dark tour through the city's most haunted locations. "
         "True crime, ghost stories, and the city's darker chapters."),
        ("{adj} Vintage Markets & Antiques Tour #{n}",
         "An {adj2} guided tour of the city's best vintage markets, antique dealers, "
         "and second-hand gems. Expert tips on what to look for and what to avoid."),
        ("{adj} Cemetery & Memorial Walk #{n}",
         "A thoughtful {adj2} guided walk through a Victorian cemetery. "
         "Famous graves, forgotten lives, remarkable epitaphs, and extraordinary local history."),
    ],
}

ADJECTIVES = [
    "Electric", "Intimate", "Wild", "Legendary", "Underground", "Immersive",
    "Exclusive", "Annual", "Sold-Out", "Premier", "Late-Night", "Epic",
    "Secret", "Community", "Award-Winning", "Interactive", "Iconic", "Sunset",
    "Groundbreaking", "Celebrated", "Unmissable", "Spectacular", "Pioneering",
    "Signature", "Flagship", "Rooftop", "Riverside", "Candlelit", "Debut",
    "Comeback", "Farewell", "Charity", "Professional", "Amateur", "Youth",
]

ADJECTIVES2 = [
    "soulful", "high-energy", "deeply personal", "genre-defining", "boundary-pushing",
    "crowd-pleasing", "technically brilliant", "emotionally resonant", "thought-provoking",
    "visually stunning", "electrifying", "unforgettable", "cutting-edge", "immersive",
    "breathtaking", "raw", "polished", "experimental", "timeless", "urgent",
    "intimate", "playful", "provocative", "quietly powerful", "wildly entertaining",
    "joyful", "unsettling", "meditative", "ferocious", "transcendent",
]

CITIES = ["London", "Berlin", "Amsterdam", "Barcelona", "Paris", "Lisbon", "Copenhagen", "Vienna"]
CITY_COORDS = {
    "London":     (51.5074, -0.1278),
    "Berlin":     (52.5200,  13.4050),
    "Amsterdam":  (52.3676,   4.9041),
    "Barcelona":  (41.3851,   2.1734),
    "Paris":      (48.8566,   2.3522),
    "Lisbon":     (38.7169,  -9.1395),
    "Copenhagen": (55.6761,  12.5683),
    "Vienna":     (48.2082,  16.3738),
}

PRICES = [0, 0, 10, 15, 20, 25, 30, 35, 50, 75, 100]


def _make_events(n_per_category: int = 500):
    now = datetime.now(timezone.utc)
    events = []
    for cat in CATEGORIES:
        templates = TEMPLATES[cat]
        venues = VENUES[cat]
        for i in range(n_per_category):
            tmpl_title, tmpl_desc = templates[i % len(templates)]
            adj  = ADJECTIVES[i % len(ADJECTIVES)]
            adj2 = ADJECTIVES2[i % len(ADJECTIVES2)]
            city = CITIES[i % len(CITIES)]
            lat, lon = CITY_COORDS[city]
            lat += random.uniform(-0.08, 0.08)
            lon += random.uniform(-0.08, 0.08)
            venue = venues[i % len(venues)]

            # series number makes each title unique and helps embeddings distinguish events
            series_n = (i // len(templates)) + 1

            title = tmpl_title.format(adj=adj, n=series_n)
            desc  = tmpl_desc.format(adj=adj, adj2=adj2, n=series_n)

            days_ahead = random.randint(1, 180)
            start = now + timedelta(days=days_ahead, hours=random.randint(9, 22))
            duration = random.choice([1, 2, 3, 4, 6, 8])
            end = start + timedelta(hours=duration)

            events.append(dict(
                title=title,
                description=desc,
                category=cat,
                location=f"{venue}, {city}",
                price=random.choice(PRICES),
                capacity=random.choice([30, 50, 100, 150, 200, 500, 1000]),
                image_url=None,
                start_time=start,
                end_time=end,
                created_by=EVAL_SYSTEM_USER_ID,
                latitude=round(lat, 6),
                longitude=round(lon, 6),
            ))
    return events


# ---------------------------------------------------------------------------
# User archetypes — defines taste distribution
# ---------------------------------------------------------------------------

ARCHETYPES = [
    {"name": "Music Lover",      "primary": ["Concerts"],              "secondary": ["Entertainment", "Parties"]},
    {"name": "Art Enthusiast",   "primary": ["Exhibitions"],           "secondary": ["Theater", "Tours"]},
    {"name": "Theater Goer",     "primary": ["Theater"],               "secondary": ["Entertainment", "Exhibitions"]},
    {"name": "Lifelong Learner", "primary": ["Education"],             "secondary": ["Business", "Recreation"]},
    {"name": "Sports Fan",       "primary": ["Sports"],                "secondary": ["Recreation", "Tours"]},
    {"name": "Entrepreneur",     "primary": ["Business"],              "secondary": ["Education", "Entertainment"]},
    {"name": "Party Animal",     "primary": ["Parties"],               "secondary": ["Concerts", "Entertainment"]},
    {"name": "Outdoor Lover",    "primary": ["Recreation"],            "secondary": ["Sports", "Tours"]},
    {"name": "Culture Seeker",   "primary": ["Tours", "Exhibitions"],  "secondary": ["Theater", "Education"]},
    {"name": "Entertained",      "primary": ["Entertainment"],         "secondary": ["Parties", "Concerts"]},
]

ACTION_WEIGHTS = {"booking": 1.0, "click": 0.5, "view": 0.3}


def _assign_archetype(user_index: int) -> dict:
    return ARCHETYPES[user_index % len(ARCHETYPES)]


def _events_for_archetype(archetype: dict, all_events_by_cat: dict) -> dict:
    primary_events   = []
    secondary_events = []
    for cat in archetype["primary"]:
        primary_events.extend(all_events_by_cat.get(cat, []))
    for cat in archetype["secondary"]:
        secondary_events.extend(all_events_by_cat.get(cat, []))
    all_other = []
    for cat in CATEGORIES:
        if cat not in archetype["primary"] and cat not in archetype["secondary"]:
            all_other.extend(all_events_by_cat.get(cat, []))
    return {
        "primary":   primary_events,
        "secondary": secondary_events,
        "other":     all_other,
    }


def _delete_existing_eval_data(db) -> None:
    """Remove all synthetic eval data so the script can regenerate cleanly."""
    eval_user_ids = [
        row.id for row in
        db.query(User.id).filter(User.email.like("%@eval.sick-events")).all()
    ]
    if not eval_user_ids:
        return
    print(f"[eval] Deleting existing eval data ({len(eval_user_ids)} users) …")
    # interactions
    db.query(UserInteraction).filter(UserInteraction.user_id.in_(eval_user_ids)).delete(synchronize_session=False)
    # bookings
    db.query(Booking).filter(Booking.user_id.in_(eval_user_ids)).delete(synchronize_session=False)
    # events owned by system user
    db.query(Event).filter(Event.created_by == EVAL_SYSTEM_USER_ID).delete(synchronize_session=False)
    # users
    db.query(User).filter(User.id.in_(eval_user_ids)).delete(synchronize_session=False)
    db.commit()
    print("[eval] Existing eval data removed.")


def _ensure_system_user(db) -> None:
    """Create the eval system user that owns synthetic events (if not present)."""
    existing = db.query(User).filter(User.id == EVAL_SYSTEM_USER_ID).first()
    if not existing:
        db.add(User(
            id=EVAL_SYSTEM_USER_ID,
            email="eval_system@eval.sick-events",
            password_hash=hash_password("eval_system_pw_not_used"),
            first_name="Eval",
            last_name="System",
        ))
        db.flush()


def main():
    db = Session()
    try:
        _delete_existing_eval_data(db)
        _ensure_system_user(db)

        print("[eval] Generating 5 000 synthetic events …")
        event_rows = _make_events(500)
        event_objs = []
        for e in event_rows:
            obj = Event(**e)
            db.add(obj)
            event_objs.append(obj)
        db.flush()

        all_events_by_cat: dict = {}
        for obj in event_objs:
            all_events_by_cat.setdefault(obj.category, []).append(obj)

        # Phase 2: create all users first, commit, then add interactions
        print("[eval] Creating 100 test users …")
        pw_hash = hash_password("evalpassword123")
        now = datetime.now(timezone.utc)

        user_profiles = []
        for i in range(100):
            uid = f"eval_user_{i:03d}"
            db.add(User(
                id=uid,
                email=f"test_user_{i:03d}@eval.sick-events",
                password_hash=pw_hash,
                first_name="TestUser",
                last_name=f"{i:03d}",
            ))
            archetype = _assign_archetype(i)
            pools     = _events_for_archetype(archetype, all_events_by_cat)
            user_profiles.append((uid, pools))

        db.commit()  # users exist before bookings reference them

        # Phase 3: create bookings and interactions
        print("[eval] Generating bookings and interactions …")
        for uid, pools in user_profiles:
            primary   = list(pools["primary"])
            secondary = list(pools["secondary"])
            other     = list(pools["other"])

            if not primary:
                continue

            random.shuffle(primary)
            random.shuffle(secondary)
            random.shuffle(other)

            n_bookings    = random.randint(5, 8)
            booked_events = primary[:n_bookings]
            if secondary:
                booked_events.append(random.choice(secondary))

            if len(booked_events) < 2:
                continue

            for j, ev in enumerate(booked_events):
                days_ago = (len(booked_events) - j) * 3 + random.randint(0, 2)
                db.add(Booking(
                    user_id=uid,
                    event_id=ev.id,
                    status="confirmed",
                    created_at=now - timedelta(days=days_ago),
                ))

            click_pool = primary[n_bookings:n_bookings + 15] + secondary[:10]
            random.shuffle(click_pool)
            for ev in click_pool[:random.randint(10, 15)]:
                db.add(UserInteraction(
                    user_id=uid, action="click", event_id=ev.id,
                    weight=ACTION_WEIGHTS["click"],
                    created_at=now - timedelta(days=random.randint(1, 30)),
                ))

            view_pool = secondary + other[:15]
            random.shuffle(view_pool)
            for ev in view_pool[:random.randint(20, 30)]:
                db.add(UserInteraction(
                    user_id=uid, action="view", event_id=ev.id,
                    weight=ACTION_WEIGHTS["view"],
                    created_at=now - timedelta(days=random.randint(1, 45)),
                ))

        db.commit()

        n_users  = db.query(User).filter(User.email.like("%@eval.sick-events")).filter(
            User.email != "eval_system@eval.sick-events").count()
        n_events = db.query(Event).filter(Event.created_by == EVAL_SYSTEM_USER_ID).count()
        n_books  = db.query(Booking).join(User, Booking.user_id == User.id).filter(
            User.email.like("%@eval.sick-events")).count()
        print(f"[eval] Done. {n_events} events | {n_users} users | {n_books} bookings")

    finally:
        db.close()


if __name__ == "__main__":
    main()
