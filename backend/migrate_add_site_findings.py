"""
One-time migration: adds real website findings, the four Google category
scores, and a separate home for "couldn't check" notes.

Adds seven nullable columns to the existing leads table:
    accessibility_score    INTEGER   -- Google Lighthouse score 0-100 or NULL
    best_practices_score   INTEGER   -- Google Lighthouse score 0-100 or NULL
    seo_score              INTEGER   -- Google Lighthouse score 0-100 or NULL
    score_coverage         INTEGER   -- how many of the 4 categories contributed (0-4)
    has_viewport           BOOLEAN   -- had a mobile viewport meta tag (raw HTML check)
    assessment_findings    JSON      -- [{id, label, detail, severity, category, count}]
    assessment_tool_notes  JSON      -- ["could not be measured because ..."]

All seven are nullable with no default, so a bare ADD COLUMN is enough and no
table is rebuilt.

WHY IT ADDS RATHER THAN REWRITES
--------------------------------
`assessment_issues` is left exactly as it is. Existing leads keep their stored
strings, which matters because the outreach and report code still reads that
field. What changes is only what NEW assessments write into it: findings only,
with tool notes moved to assessment_tool_notes.

NO BACKFILL, ON PURPOSE
-----------------------
This script does not invent findings or scores for the 64 already-assessed
leads. Their old `assessment_issues` values were produced by checks that were
partly broken (the SSL trust store, and a mobile audit Lighthouse has since
removed), so copying them forward would preserve false claims. They are
corrected by re-running the assessment (or by recheck_ssl_findings.py for the
SSL part alone), which measures the sites again rather than guessing.

Safe to run more than once — each column is checked before it is added.

Run this once from the backend/ folder (with venv active), BEFORE restarting
the server:
    python migrate_add_site_findings.py
"""
import sqlite3

from config import settings

if not settings.database_url.startswith("sqlite"):
    print(f"DATABASE_URL is '{settings.database_url}', not SQLite — this script doesn't apply. Skipping.")
    raise SystemExit(0)

db_path = settings.database_url.replace("sqlite:///", "")

# column name -> SQL type. Order matters only for readability.
NEW_COLUMNS = [
    ("accessibility_score", "INTEGER"),
    ("best_practices_score", "INTEGER"),
    ("seo_score", "INTEGER"),
    ("score_coverage", "INTEGER"),
    ("has_viewport", "BOOLEAN"),
    ("assessment_findings", "JSON"),
    ("assessment_tool_notes", "JSON"),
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
    print(f"Added {len(added)} column(s) to leads ({len(NEW_COLUMNS)} checked).")
    print("Existing leads are untouched: no finding, score or note was invented for them.")
    print("")
    print("Next: restart the server, then Re-run Assessment on the leads you care about")
    print("so their findings are measured again with the fixed checks.")
else:
    print("")
    print("Nothing to do — all columns were already present.")

conn.close()
