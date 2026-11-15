"""
Standalone test for the Hunter.io enrichment integration — independent of
the Discover pipeline (which needs a LocationIQ key, separately gated).

Run this once from the backend/ folder (with venv active):
    python test_enrichment.py yourdomain.com

Pick any real company domain you like to test against (e.g. a business
you know, or your own). Hunter's free tier has a monthly search limit, so
don't loop this over many domains without checking your quota at
hunter.io/api-keys.

Reads your Hunter key from the database (the same live settings the Config
screen edits) — not from .env — so this always tests against whatever key
is actually active in the running app.
"""
import asyncio
import sys

from db.config_service import get_app_settings
from db.database import SessionLocal
from modules.enrichment import EnrichmentFailed, EnrichmentNotConfigured, find_company_emails


async def main():
    if len(sys.argv) < 2:
        print("Usage: python test_enrichment.py <domain-or-url>")
        print("Example: python test_enrichment.py stripe.com")
        sys.exit(1)

    target = sys.argv[1]
    if not target.startswith("http"):
        target = f"https://{target}"

    print(f"Querying Hunter.io for emails on: {target}\n")

    db = SessionLocal()
    app_settings = get_app_settings(db)

    try:
        results = await find_company_emails(
            target,
            hunter_api_key=app_settings.hunter_api_key,
            request_delay=app_settings.request_delay_seconds,
        )
    except EnrichmentNotConfigured as exc:
        print(f"NOT CONFIGURED: {exc}")
        sys.exit(1)
    except EnrichmentFailed as exc:
        print("LOOKUP FAILED — Hunter could not be asked, so this says nothing")
        print("about whether the domain has emails:")
        print(f"  {exc}")
        sys.exit(1)
    finally:
        db.close()

    if not results:
        print("No emails found for this domain. Hunter answered normally, so this is a")
        print("real 'no' — the domain genuinely has none on record.")
        return

    print(f"Found {len(results)} email(s):\n")
    for entry in results:
        name = f"{entry.get('first_name', '')} {entry.get('last_name', '')}".strip() or "(name unknown)"
        position = entry.get("position") or "(position unknown)"
        verified = "verified" if entry["verified"] else "unverified"
        print(f"  - {entry['email']}  [{verified}]  — {name}, {position}")


if __name__ == "__main__":
    asyncio.run(main())
