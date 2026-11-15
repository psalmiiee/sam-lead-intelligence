"""
One-time migration: adds the locationiq_api_key column to the existing
app_settings table (needed for the LocationIQ discovery source). Same
reasoning as migrate_add_contact_email.py — SQLAlchemy's init_db() only
creates missing TABLES, not missing COLUMNS on tables that already exist.

Safe to run more than once — checks first, does nothing if the column is
already there.

Run this once from the backend/ folder (with venv active):
    python migrate_add_locationiq_key.py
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

if "locationiq_api_key" in columns:
    print("locationiq_api_key column already exists — nothing to do.")
else:
    cursor.execute("ALTER TABLE app_settings ADD COLUMN locationiq_api_key TEXT")
    conn.commit()
    print("Added locationiq_api_key column to app_settings. Your existing settings are untouched.")

conn.close()
