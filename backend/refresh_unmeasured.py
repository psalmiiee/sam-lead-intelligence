"""
Re-check the leads that were never successfully measured.

A lead counts as "never measured" when it has a saved website address but no
performance score and no stored findings — the PageSpeed run failed or was
blocked, so the tool knows nothing about that site. This script runs exactly
the same assessment the Refresh button runs, one lead at a time, and saves each
result on its own so one bad site cannot undo the others.

Nothing is invented: a lead whose PageSpeed call fails again simply keeps its
existing tool note saying so.

Usage (from the backend folder, with the venv python):
    python refresh_unmeasured.py --dry-run        # list what would be checked
    python refresh_unmeasured.py --limit 1        # prove PageSpeed answers
    python refresh_unmeasured.py                  # the whole batch
"""

import argparse
import asyncio
import json
import sys
import time

# Business names are not cp1252: a run must never die because a company name
# contains a character the console encoding cannot represent.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from db.config_service import get_app_settings
from db.database import SessionLocal
from db.models import Lead
from routers.leads import _refresh_one_lead


def _findings(value):
    if not value:
        return []
    if isinstance(value, list):
        return value
    try:
        parsed = json.loads(value)
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else []


def unmeasured_leads(db, only_ids=None):
    """Saved address, no score, no findings — i.e. the check never landed."""
    candidates = []
    for lead in db.query(Lead).filter(Lead.deleted_at.is_(None)).order_by(Lead.id.asc()).all():
        if only_ids and lead.id not in only_ids:
            continue
        if not (lead.website_url or "").strip():
            continue
        if lead.performance_score is not None:
            continue
        if _findings(lead.assessment_findings):
            continue
        candidates.append(lead)
    return candidates


async def run(batch_size=30, dry_run=False, only_ids=None):
    db = SessionLocal()
    try:
        pending = unmeasured_leads(db, only_ids)
        leads = pending[:batch_size] if batch_size else pending
        print(
            f"never measured: {len(pending)} lead(s) — this batch takes {len(leads)}, "
            f"leaving {len(pending) - len(leads)} for the next run",
            flush=True,
        )
        if dry_run:
            for lead in leads:
                print(f"  {lead.id:4} {lead.company_name[:40]:40} {(lead.website_url or '')[:50]}", flush=True)
            return

        settings = get_app_settings(db)
        delay = max(0.0, float(settings.request_delay_seconds or 0))
        counts = {"refreshed": 0, "failed": 0, "skipped": 0}
        started = time.time()
        for index, lead in enumerate(leads, start=1):
            try:
                result = await _refresh_one_lead(lead, db, settings)
            except Exception as exc:  # a database failure, not one bad site
                db.rollback()
                counts["failed"] += 1
                print(f"[{index}/{len(leads)}] {lead.company_name[:34]:34} DB ERROR {type(exc).__name__}", flush=True)
                continue
            status = result.get("status", "failed")
            counts[status] = counts.get(status, 0) + 1
            detail = result.get("error") or result.get("reason") or ""
            print(
                f"[{index}/{len(leads)}] {lead.company_name[:34]:34} {status:9} "
                f"score={result.get('score')} {detail[:70]}",
                flush=True,
            )
            if index < len(leads):
                await asyncio.sleep(delay)
        elapsed = int(time.time() - started)
        print(
            f"\nDONE in {elapsed // 60}m{elapsed % 60}s — "
            f"refreshed {counts['refreshed']}, failed {counts['failed']}, skipped {counts['skipped']}",
            flush=True,
        )
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--batch-size",
        type=int,
        default=30,
        help="leads per run (default 30); 0 means the whole remaining list",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--ids",
        default="",
        help="comma-separated lead ids to re-check (default: every never-measured lead)",
    )
    args = parser.parse_args()
    only_ids = {int(x) for x in args.ids.replace(" ", "").split(",") if x} if args.ids else None
    sys.exit(
        asyncio.run(run(batch_size=args.batch_size, dry_run=args.dry_run, only_ids=only_ids)) or 0
    )
