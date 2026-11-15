"""
One-time migration: adds the new contact_email column to the existing
app_settings table. SQLAlchemy's init_db() only creates missing TABLES, not
missing COLUMNS on tables that already exist — so this handles it directly
via SQL, preserving every value already saved (your Hunter key, sender
identity, etc.).

Safe to run more than once — it checks whether the column already exists
first and does nothing if so.

Run this once from the backend/ folder (with venv active):
    python migrate_add_contact_email.py
"""
import sqlite3

from config import settings

# This migration is SQLite-specific (ALTER TABLE ... ADD COLUMN). If you've
# switched DATABASE_URL to something else, this script isn't the right tool
# — say so loudly rather than silently doing nothing useful.
if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(app_settings)")
columns = [row[1] for row in cursor.fetchall()]

if "contact_email" in columns:
    print("contact_email column already exists — nothing to do.")
else:
    cursor.execute("ALTER TABLE app_settings ADD COLUMN contact_email TEXT")
    conn.commit()
    print("Added contact_email column to app_settings. Your existing settings are untouched.")

conn.close()
