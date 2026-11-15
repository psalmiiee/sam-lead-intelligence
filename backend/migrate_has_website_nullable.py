"""
Migration: makes Lead.has_website nullable, enabling a genuine three-state
model — True (has a website), False (a human confirmed there is none), or
None (not yet checked) — instead of forcing every not-yet-checked
LocationIQ lead into a false "confirmed no website" claim.

SQLite cannot loosen a column's NOT NULL constraint in place, so this does
a standard, safe rebuild:
  1. Back up your database file first (leads.db.bak) — always, no exceptions.
  2. Rename the existing `leads` table out of the way.
  3. Let SQLAlchemy create a fresh `leads` table from the CURRENT models.py
     (guaranteeing the new schema matches the code exactly, rather than us
     hand-writing SQL that could drift from it).
  4. Copy every row of real data across.
  5. Drop the renamed old table.

Safe to run more than once — if has_website is already nullable, it does
nothing and exits.

Run this once from the backend/ folder (with venv active):
    python migrate_has_website_nullable.py
"""
import shutil
import sqlite3

from config import settings
from db.database import Base, engine
import db.models  # noqa: F401 — ensure models are registered on Base.metadata

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

# --- Check whether this migration is even needed, before touching anything ---
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(leads)")
columns_info = cursor.fetchall()
conn.close()

has_website_col = next((c for c in columns_info if c[1] == "has_website"), None)
if has_website_col is None:
    print("Could not find a has_website column on the leads table — nothing to migrate.")
    raise SystemExit(1)

# column tuple layout: (cid, name, type, notnull, dflt_value, pk)
already_nullable = has_website_col[3] == 0
if already_nullable:
    print("has_website is already nullable — nothing to do.")
    raise SystemExit(0)

# --- Back up first. Always. This touches real lead data. ---
backup_path = f"{db_path}.bak"
shutil.copy(db_path, backup_path)
print(f"Backed up {db_path} to {backup_path} before making any changes.")

# --- Rebuild ---
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys=OFF")
cursor.execute("ALTER TABLE leads RENAME TO leads_old")
conn.commit()

# SQLite does NOT rename a table's explicitly-named indexes (ix_leads_id,
# etc.) when the table itself is renamed — they stay attached to
# leads_old under their original names. Since index names must be unique
# database-wide, creating the new `leads` table below would collide with
# these leftover names unless we drop them first. Auto-generated indexes
# backing a UNIQUE/PK constraint (sql IS NULL here) move with the table
# safely and must NOT be touched.
cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='leads_old'")
old_indexes = cursor.fetchall()
for name, sql in old_indexes:
    if sql is not None:
        cursor.execute(f"DROP INDEX {name}")
        print(f"Dropped stale index from the old table: {name}")
conn.commit()
conn.close()

print("Creating new leads table from the current model definition...")
Base.metadata.tables["leads"].create(bind=engine)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(leads_old)")
old_columns = [c[1] for c in cursor.fetchall()]
cursor.execute("PRAGMA table_info(leads)")
new_columns = [c[1] for c in cursor.fetchall()]

shared_columns = [c for c in old_columns if c in new_columns]
missing_in_new = [c for c in old_columns if c not in new_columns]
if missing_in_new:
    print(f"NOTE: these old columns have no home in the new schema and will be dropped: {missing_in_new}")

columns_sql = ", ".join(shared_columns)
cursor.execute(f"INSERT INTO leads ({columns_sql}) SELECT {columns_sql} FROM leads_old")
row_count = cursor.rowcount
conn.commit()

cursor.execute("DROP TABLE leads_old")
conn.commit()
cursor.execute("PRAGMA foreign_keys=ON")
conn.close()

print(f"Migration complete — {row_count} lead(s) preserved exactly as they were.")
print(f"has_website is now nullable. A backup of your old database is saved at: {backup_path}")
