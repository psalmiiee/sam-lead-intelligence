"""
One-time migration: adds two new columns to the existing leads table —
notes (freeform text) and status_changed_at (tracks when status last
actually changed, needed for the upcoming follow-up-reminders feature).

Both are simple nullable ADD COLUMN operations — no table rebuild needed,
unlike the has_website migration.

The lead_activity table is NOT part of this script — it's a brand new
table, and your server already creates it automatically on startup
(init_db() only needs to CREATE missing tables, which it already does).

Safe to run more than once — skips any column that already exists.

Run this once from the backend/ folder (with venv active):
    python migrate_add_notes_and_status_tracking.py
"""
import sqlite3
from datetime import datetime

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(leads)")
columns = [row[1] for row in cursor.fetchall()]

if "notes" in columns:
    print("notes column already exists — skipping.")
else:
    cursor.execute("ALTER TABLE leads ADD COLUMN notes TEXT")
    print("Added notes column.")

if "status_changed_at" in columns:
    print("status_changed_at column already exists — skipping.")
else:
    cursor.execute("ALTER TABLE leads ADD COLUMN status_changed_at DATETIME")
    # Backfill existing leads with their created_at as a reasonable starting
    # point — otherwise every existing lead would show "status changed:
    # never", which isn't quite right either (they've been in their
    # current status since at least creation).
    cursor.execute("UPDATE leads SET status_changed_at = created_at WHERE status_changed_at IS NULL")
    print("Added status_changed_at column and backfilled it from created_at for existing leads.")

conn.commit()
conn.close()
print("Migration complete.")
