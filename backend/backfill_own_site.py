"""
Judge whether each saved website address belongs to the business that owns it.

Dry-run by default: it prints what it would write and changes nothing. Pass
--apply to write the columns, which first copies the database to
leads.db.bak-before-own-site so the previous state can be restored.

Only the two columns added by migrate_add_own_site_flag.py are touched. No
measurement is re-run, and a lead whose address cannot be judged is left as
NULL ("cannot tell") rather than being marked against it.

Run from the backend/ folder with the venv python:
    python backfill_own_site.py            # preview
    python backfill_own_site.py --apply    # write
"""
import argparse
import shutil
from datetime import datetime

from db.database import SessionLocal
from db.models import Lead
from modules.own_site import classify


def main(apply: bool) -> None:
    db = SessionLocal()
    try:
        leads = db.query(Lead).filter(Lead.deleted_at.is_(None)).order_by(Lead.id.asc()).all()
        counts = {True: 0, False: 0, None: 0}
        changes = []
        for lead in leads:
            is_own, reason = classify(lead.company_name, lead.website_url)
            counts[is_own] = counts.get(is_own, 0) + 1
            if lead.website_is_own != is_own or lead.website_own_note != reason:
                changes.append((lead, is_own, reason))

        for lead, is_own, reason in changes:
            label = {True: "own site", False: "NOT theirs", None: "cannot tell"}[is_own]
            print(f"  {lead.id:4} {label:12} {lead.company_name[:34]:34} {reason[:78]}")

        print(
            f"\ntotal {len(leads)} | own site {counts[True]} | not theirs {counts[False]} | "
            f"cannot tell {counts[None]} | rows to change {len(changes)}"
        )

        if not apply:
            print("\nDry run — nothing written. Re-run with --apply to save these.")
            return

        if not changes:
            print("Nothing to write.")
            return

        backup = f"leads.db.bak-before-own-site-{datetime.now():%Y%m%d-%H%M%S}"
        shutil.copy2("leads.db", backup)
        print(f"\nBackup written to {backup}")

        for lead, is_own, reason in changes:
            lead.website_is_own = is_own
            lead.website_own_note = reason
        db.commit()
        print(f"Saved {len(changes)} lead(s).")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    main(apply=args.apply)
