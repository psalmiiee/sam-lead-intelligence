"""
One-time migration: adds the two screenshot columns to the existing leads
table.

  website_screenshot  TEXT                      (nullable, holds a base64 image)
  has_screenshot      BOOLEAN NOT NULL DEFAULT 0

has_screenshot is NOT NULL in the model, so it's added WITH a default —
SQLite applies it to every existing lead immediately (all existing leads
correctly start as "no screenshot", since none was ever stored).

Your existing leads won't have screenshots until they're reassessed
("Re-run Assessment" on the lead detail page) — nothing captured one
before this feature existed, and this script does not invent any.

Safe to run more than once — skips any column that already exists.

Run this once from the backend/ folder (with venv active):
    python migrate_add_screenshot.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(leads)")
columns = [row[1] for row in cursor.fetchall()]

if "website_screenshot" in columns:
    print("website_screenshot already exists — skipping.")
else:
    cursor.execute("ALTER TABLE leads ADD COLUMN website_screenshot TEXT")
    print("Added website_screenshot.")

if "has_screenshot" in columns:
    print("has_screenshot already exists — skipping.")
else:
    cursor.execute("ALTER TABLE leads ADD COLUMN has_screenshot BOOLEAN NOT NULL DEFAULT 0")
    print("Added has_screenshot (existing leads default to 0 / no screenshot).")

conn.commit()
conn.close()
print("Migration complete.")
