"""
Read-only Hunter.io diagnostic.

Reads the Hunter API key from leads.db (never prints it), sends ONE real
domain-search request, and prints what came back: HTTP status, Hunter's own
error message if any, how many emails were found, and how many your app's
current code would actually keep.

Writes nothing. Changes no lead. Safe to run with the server stopped.

Run from the backend/ folder with venv active:
    python check_hunter.py acmeplumbing.com

Add --badkey to deliberately send an INVALID key instead of the stored one.
That proves the app reports a rejection as a failure rather than as
"no emails found". It never reads or sends your real key when used:
    python check_hunter.py acmeplumbing.com --badkey
"""
import asyncio
import sys

import httpx

from db.database import SessionLocal
from db.models import AppSettings

HUNTER_DOMAIN_SEARCH_URL = "https://api.hunter.io/v2/domain-search"


def mask(key: str) -> str:
    """Show only enough to recognise which key it is, never the key itself."""
    if not key:
        return "(none)"
    return f"{key[:4]}...{key[-4:]} (length {len(key)})"


async def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python check_hunter.py <domain>")
        print("Example: python check_hunter.py example.com")
        raise SystemExit(1)

    domain = sys.argv[1].strip().lower()
    domain = domain.removeprefix("https://").removeprefix("http://").removeprefix("www.").rstrip("/")

    # --badkey deliberately sends an invalid key, to prove that a rejection is
    # reported as a failure rather than quietly looking like "no emails".
    badkey = "--badkey" in sys.argv[2:]

    if badkey:
        # No key is read from the database at all in this mode.
        api_key = "deliberately-invalid-test-key"
        print(f"Domain being looked up : {domain}")
        print("Hunter API key         : (deliberately INVALID — --badkey mode)")
        print("                         your real key is not read or sent")
        print()
    else:
        db = SessionLocal()
        try:
            settings = db.query(AppSettings).first()
            if settings is None:
                print("No settings row found in the database.")
                raise SystemExit(1)
            api_key = settings.hunter_api_key
        finally:
            db.close()

        print(f"Domain being looked up : {domain}")
        print(f"Hunter API key on file  : {mask(api_key)}")
        print()

        if not api_key:
            print("No Hunter API key is set, so no lookup is possible.")
            print("Add it on the Config screen first.")
            raise SystemExit(1)

    params = {"domain": domain, "api_key": api_key, "limit": 5}
    print("Sending one real request to Hunter...")
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(HUNTER_DOMAIN_SEARCH_URL, params=params)
        except httpx.TimeoutException:
            print("RESULT: the request timed out. Hunter did not answer within 15 seconds.")
            print("This is a network/connectivity problem, not a key or quota problem.")
            raise SystemExit(2)
        except httpx.HTTPError as exc:
            print(f"RESULT: the request failed before reaching Hunter: {type(exc).__name__}")
            print("This is a network problem, not a key or quota problem.")
            raise SystemExit(2)

    print(f"HTTP status            : {resp.status_code}")
    print()

    try:
        payload = resp.json()
    except ValueError:
        print("Hunter did not return JSON. First 300 characters of the reply:")
        print(resp.text[:300])
        raise SystemExit(2)

    # Hunter reports its errors inside the JSON body, not only in the status.
    errors = payload.get("errors")
    if errors:
        print("Hunter reported an ERROR in the reply body:")
        for err in errors:
            print(f"  - id={err.get('id')}  code={err.get('code')}  details={err.get('details')}")
        print()
        print("This is the real reason. Your app's current code would turn this into")
        print("an empty list, i.e. it would look exactly like 'no emails found'.")
        raise SystemExit(3)

    if resp.status_code != 200:
        print(f"Non-200 status with no error field. Reply body:")
        print(resp.text[:300])
        raise SystemExit(3)

    data = payload.get("data", {})
    emails = data.get("emails", [])
    print(f"Organization           : {data.get('organization')}")
    print(f"Emails returned        : {len(emails)}")
    print()

    if not emails:
        print("RESULT: Hunter answered correctly. This domain genuinely has no")
        print("discoverable emails. That is a real 'no', not a failure.")
        return

    print("Emails (as Hunter returned them):")
    for entry in emails:
        status = (entry.get("verification") or {}).get("status")
        confidence = entry.get("confidence")
        print(f"  {entry.get('value')}  verification={status}  confidence={confidence}")

    print()
    print("What your app's current code would keep from that:")
    for entry in emails:
        value = entry.get("value")
        verified = (entry.get("verification") or {}).get("status") == "valid"
        print(f"  {value}  ->  stored as verified={verified}")
    print()
    print("The first entry is the one your app writes onto the lead.")


if __name__ == "__main__":
    asyncio.run(main())
