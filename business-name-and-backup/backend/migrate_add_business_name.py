"""
One-time migration: adds the business_name column to the existing
app_settings table.

Used by the printable audit report and the proposal page as the "your
business" line. It is nullable with no default, so a bare ADD COLUMN is
enough — existing rows simply get NULL, which the documents treat as
"not set" and show as a placeholder.

Safe to run more than once — does nothing if the column already exists.

Run this once from the backend/ folder (with venv active), BEFORE restarting
the server:
    python migrate_add_business_name.py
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

if "business_name" in columns:
    print("business_name column already exists — nothing to do.")
else:
    cursor.execute("ALTER TABLE app_settings ADD COLUMN business_name VARCHAR")
    conn.commit()
    print("Added business_name to app_settings. Your existing settings are untouched.")

conn.close()
