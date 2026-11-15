"""
Diagnostic: calls PageSpeed Insights with the SAME parameters the app uses
and reports exactly where (or whether) a screenshot appears in Google's
real response. Prints structure only — never the image data itself.

Run from the backend/ folder (venv active), with any real website:
    python check_pagespeed_screenshot.py example.com

It uses your saved PageSpeed key from the Config screen if you have one
(a key just raises the quota; PageSpeed also works without one at low volume).
"""
import asyncio
import sys

import httpx

from db.config_service import get_app_settings
from db.database import SessionLocal
from modules.screenshots import describe_screenshot_fields

PAGESPEED_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


async def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "example.com"
    if not target.startswith("http"):
        target = f"https://{target}"

    db = SessionLocal()
    try:
        key = get_app_settings(db).pagespeed_api_key
    finally:
        db.close()

    params = {"url": target, "strategy": "mobile", "category": "PERFORMANCE"}
    if key:
        params["key"] = key

    print(f"Requesting PageSpeed for: {target}")
    print(f"Using a saved PageSpeed key: {'yes' if key else 'no (no key saved — Google will refuse this request)'}")
    print("(this can take 10-40 seconds)\n")

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            resp = await client.get(PAGESPEED_URL, params=params)
        except httpx.RequestError as exc:
            print(f"NETWORK ERROR: {exc}")
            return

    print(f"HTTP status: {resp.status_code}")
    if resp.status_code != 200:
        print("Response body (first 600 chars):")
        print(resp.text[:600])
        print("\nA non-200 here means the assessment itself fails in the app too —")
        print("that's a different problem from screenshots (often quota: 429).")
        return

    try:
        data = resp.json()
    except ValueError:
        print("Response was not valid JSON.")
        return

    lighthouse_result = data.get("lighthouseResult")
    if isinstance(lighthouse_result, dict):
        print(f"lighthouseResult keys: {sorted(lighthouse_result.keys())}\n")
    else:
        print(f"No lighthouseResult in the response. Top-level keys: {sorted(data.keys())}\n")

    for line in describe_screenshot_fields(lighthouse_result):
        print(line)


if __name__ == "__main__":
    asyncio.run(main())
