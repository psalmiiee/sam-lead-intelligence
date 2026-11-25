"""
One-time migration: adds the "is this website theirs?" columns.

    website_is_own   BOOLEAN  -- True / False / NULL (cannot tell), see
                                 modules/own_site.py for the rules
    website_own_note TEXT     -- the plain-language reason for that answer

Both are nullable with no default, so a bare ADD COLUMN is enough and the
leads table is not rebuilt. Existing rows start as NULL ("not judged yet") and
are filled by backfill_own_site.py, which decides from the saved address —
no assessment is re-run and nothing is guessed.

Safe to run more than once: each column is checked before it is added.

Run from the backend/ folder with the venv python:
    python migrate_add_own_site_flag.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

NEW_COLUMNS = [
    ("website_is_own", "BOOLEAN"),
    ("website_own_note", "TEXT"),
]

conn = sqlite3.connect(db_path)
try:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(leads)").fetchall()}
    added = []
    for name, sql_type in NEW_COLUMNS:
        if name in existing:
            print(f"  {name}: already present, skipped.")
            continue
        conn.execute(f"ALTER TABLE leads ADD COLUMN {name} {sql_type}")
        added.append(name)
    conn.commit()
    if added:
        print(f"Added: {', '.join(added)}")
    print("Migration complete. Run backfill_own_site.py to judge existing leads.")
finally:
    conn.close()
