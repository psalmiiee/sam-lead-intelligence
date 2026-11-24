"""
One-time migration: adds app_settings.brave_search_api_key.

Safe to run more than once — the column is only added if it is missing.
Run from the backend/ folder before restarting the server:
    python migrate_add_brave_search_key.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")
conn = sqlite3.connect(db_path)
try:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(app_settings)")}
    if "brave_search_api_key" in columns:
        print("brave_search_api_key already exists — nothing to do.")
    else:
        conn.execute("ALTER TABLE app_settings ADD COLUMN brave_search_api_key VARCHAR")
        conn.commit()
        print("Added app_settings.brave_search_api_key.")
finally:
    conn.close()
