"""
One-time migration: adds the deleted_at column to the existing leads table
(needed for soft-delete / Recently Deleted / Undo). A simple nullable
column addition — unlike the has_website migration, this doesn't touch
any existing constraint, so a plain ALTER TABLE ADD COLUMN is enough, no
table rebuild needed.

Safe to run more than once — does nothing if the column already exists.

Run this once from the backend/ folder (with venv active):
    python migrate_add_deleted_at.py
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

if "deleted_at" in columns:
    print("deleted_at column already exists — nothing to do.")
else:
    cursor.execute("ALTER TABLE leads ADD COLUMN deleted_at DATETIME")
    conn.commit()
    print("Added deleted_at column to leads. Every existing lead defaults to NULL (not deleted).")

conn.close()
