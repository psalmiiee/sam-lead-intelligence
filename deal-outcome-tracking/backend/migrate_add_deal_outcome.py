"""
One-time migration: adds outcome + deal-value tracking to the existing
leads table.

Adds four nullable columns:
    deal_outcome     VARCHAR    -- "Won" | "Lost" | "No Reply" | NULL (not recorded)
    deal_outcome_at  DATETIME   -- when the outcome was set
    deal_value       FLOAT      -- what it was worth, in deal_currency
    deal_currency    VARCHAR(3) -- ISO code the user typed, e.g. "EUR"

All four are nullable with no default, so a bare ADD COLUMN is enough:
existing rows simply get NULL, which the app reads as "no outcome recorded
yet" — visibly different from "Lost". No existing value is changed and no
table is rebuilt.

Why no backfill: the tool has no way to know whether any past lead became
a client. Filling these in from the status field would be inventing
revenue figures, which is the one thing this project must never do.

Safe to run more than once — each column is checked before it is added, so
running it a second time does nothing.

Run this once from the backend/ folder (with venv active), BEFORE restarting
the server:
    python migrate_add_deal_outcome.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

# column name -> SQL type. Order matters only for readability.
NEW_COLUMNS = [
    ("deal_outcome", "VARCHAR"),
    ("deal_outcome_at", "DATETIME"),
    ("deal_value", "FLOAT"),
    ("deal_currency", "VARCHAR(3)"),
]

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(leads)")
columns = [row[1] for row in cursor.fetchall()]

if not columns:
    print("No 'leads' table found — start the app once first so it creates the database, then run this.")
    conn.close()
    raise SystemExit(1)

added = []
for name, sql_type in NEW_COLUMNS:
    if name in columns:
        print(f"  {name}: already exists — skipped.")
        continue
    cursor.execute(f"ALTER TABLE leads ADD COLUMN {name} {sql_type}")
    added.append(name)
    print(f"  {name}: added.")

if added:
    conn.commit()
    print("")
    print(f"Added {len(added)} column(s) to leads. Existing leads are untouched and have no outcome recorded.")
else:
    print("")
    print("Nothing to do — all columns were already present.")

conn.close()
