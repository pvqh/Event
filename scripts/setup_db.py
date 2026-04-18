
import os
import sys
import pathlib

# ── Load .env if present (so the script works without exporting vars manually)
env_file = pathlib.Path(__file__).parent.parent / ".env"
if env_file.exists():
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())

# ── Resolve DATABASE_URL
DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    print("ERROR: DATABASE_URL is not set.")
    print("       Copy .env.example to .env and fill in your database connection string.")
    sys.exit(1)

# "postgresql://", not "postgres://"
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# ── Run the SQL file
try:
    import psycopg2
except ImportError:
    print("ERROR: psycopg2 is not installed. Run: pip install psycopg2-binary")
    sys.exit(1)

sql_file = pathlib.Path(__file__).parent / "setup_db.sql"
sql = sql_file.read_text()

print(f"Connecting to database...")
try:
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    cur = conn.cursor()

    print("Running setup_db.sql ...")
    cur.execute(sql)

    # Verify by listing tables
    cur.execute("""
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
    """)
    tables = [r[0] for r in cur.fetchall()]
    print(f"\nDone! Tables in your database:")
    for t in tables:
        print(f"  ✓  {t}")

    conn.close()
    print("\nSetup complete. You can now start the app.")
    print("  Optional: python3 scripts/import_csv.py   (seeds 5000+ events)")

except psycopg2.OperationalError as e:
    print(f"\nERROR: Could not connect to the database:\n  {e}")
    print("\nCheck that:")
    print("  1. PostgreSQL is running locally")
    print("  2. DATABASE_URL in your .env is correct")
    print("  3. The database exists (create it with: createdb sickevents)")
    sys.exit(1)
except Exception as e:
    print(f"\nERROR during setup:\n  {e}")
    sys.exit(1)
