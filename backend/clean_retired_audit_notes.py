"""
Removes two obsolete tool notes that the old findings code wrote onto every
assessed lead.

WHAT IT TOUCHES
---------------
Only `assessment_tool_notes`, and only to drop these two exact strings:

    "Tap-target size could not be measured — Lighthouse no longer reports this audit."
    "Legible font size could not be measured — Lighthouse no longer reports this audit."

Nothing else is changed: no finding, no score, no URL, no status. Any other
note a lead carries (for example "SSL certificate could not be verified from
this computer") is kept exactly as it is.

WHY THIS EXISTS
---------------
Lighthouse removed the `tap-targets` and `font-size` audits from its report
entirely. The old `MISSING_AUDIT_NOTES` map still expected them, so whenever
they were absent — which is now always — it wrote a note. Those notes were
identical for every business and described Google's tool, not the site.

The "Partly Unchecked" filter matches any lead whose tool-note list is not
empty, so all 145 assessed leads matched it, and every Refresh Leads run wrote
the same two notes straight back. The filter could never empty.

`modules/site_findings.py` is fixed, so a NEW assessment stores no such note.
These stored rows still hold the old text; this script is what removes it,
without spending a single PageSpeed call.

USAGE
-----
    python clean_retired_audit_notes.py             # dry run — changes nothing
    python clean_retired_audit_notes.py --apply     # writes the cleanup

Run it from the backend/ folder with the venv active. The server can stay
running: each lead is updated on its own.
"""
import argparse
import json

from db.database import SessionLocal
from db.models import Lead

RETIRED_NOTES = (
    "Tap-target size could not be measured — Lighthouse no longer reports this audit.",
    "Legible font size could not be measured — Lighthouse no longer reports this audit.",
)


def notes_of(value):
    """The stored note list, or [] when there is nothing usable to read."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def main():
    parser = argparse.ArgumentParser(
        description="Drop the two retired-audit notes from every lead's tool notes.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the cleanup (without it this is a dry run)",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        leads = db.query(Lead).filter(Lead.deleted_at.is_(None)).all()
        would_change = []
        notes_removed = 0

        for lead in leads:
            notes = notes_of(lead.assessment_tool_notes)
            if not notes:
                continue
            kept = [n for n in notes if n not in RETIRED_NOTES]
            if len(kept) == len(notes):
                continue
            notes_removed += len(notes) - len(kept)
            would_change.append((lead, kept))

        print(f"Leads examined: {len(leads)}")
        print(f"Leads holding a retired-audit note: {len(would_change)}")
        print(f"Retired notes to remove: {notes_removed}")

        left_with_real_notes = sum(1 for _lead, kept in would_change if kept)
        print(
            f"  of those, {len(would_change) - left_with_real_notes} will leave "
            f"'Partly Unchecked' entirely, {left_with_real_notes} keep a real note"
        )

        if not would_change:
            print("\nNothing to clean.")
            return 0

        if not args.apply:
            print("\nDry run — nothing was written.")
            print("If that looks right, run this again with --apply:")
            print("    python clean_retired_audit_notes.py --apply")
            return 0

        for lead, kept in would_change:
            lead.assessment_tool_notes = kept

        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"\nThe cleanup was rolled back, nothing changed: {exc}")
            return 1

        print(f"\nDone — {len(would_change)} lead(s) updated, {notes_removed} note(s) removed.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
