"""
One-time migration: adds the follow_up_reminder_days column to the existing
app_settings table (needed for the Follow-Up Reminders feature).

Unlike a plain nullable column, this one is NOT NULL in the model with a
default of 7 — so the ALTER TABLE below includes DEFAULT 7, which SQLite
applies to the existing settings row immediately. A bare ADD COLUMN would
leave your existing row NULL and the next Config load would fail.

Safe to run more than once — does nothing if the column already exists.

Run this once from the backend/ folder (with venv active):
    python migrate_add_follow_up_days.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(app_settings)")
columns = [row[1] for row in cursor.fetchall()]

if "follow_up_reminder_days" in columns:
    print("follow_up_reminder_days column already exists — nothing to do.")
else:
    cursor.execute("ALTER TABLE app_settings ADD COLUMN follow_up_reminder_days INTEGER NOT NULL DEFAULT 7")
    conn.commit()
    print("Added follow_up_reminder_days to app_settings (default 7 days). Your existing settings are untouched.")

conn.close()
