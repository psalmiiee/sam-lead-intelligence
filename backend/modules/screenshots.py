"""
Screenshot handling for website assessments. Deliberately free of any
third-party imports so the logic can be unit-tested anywhere.

Source: PageSpeed Insights returns the last frame of its lab page-load as
lighthouseResult.audits["final-screenshot"].details.data — a
"data:image/jpeg;base64,..." string. Two honest limits worth remembering:
  * It's a MOBILE-viewport capture of the page load (not a full-page
    capture), because that's the strategy the assessment requests.
  * If a site blocks Google's test bot or serves an error page, that is
    what the screenshot will show. The report page therefore lets a human
    untick the screenshot before printing.

Google has moved screenshot-related fields in the API response before, so
extraction is defensive: anything unexpected yields None (no screenshot),
never an exception.
"""
import base64
import binascii

# SVG is deliberately NOT allowed — it can carry scripts. Raster only.
ALLOWED_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp"}

# Real mobile screenshots are tens of KB. Anything this large is not what
# we expect, and we'd rather store nothing than bloat the database.
MAX_SCREENSHOT_CHARS = 1_500_000


def decode_data_uri(data_uri: str) -> tuple[bytes, str]:
    """
    Decodes a base64 image data URI into (raw_bytes, media_type).
    Raises ValueError for anything malformed, non-base64, non-raster, or
    corrupt — callers decide whether that means "skip" or "500".
    """
    if not isinstance(data_uri, str) or not data_uri.startswith("data:"):
        raise ValueError("not a data URI")

    header, separator, payload = data_uri.partition(",")
    if not separator:
        raise ValueError("malformed data URI (no payload separator)")

    meta_parts = header[len("data:"):].split(";")
    media_type = meta_parts[0].strip().lower()
    if "base64" not in [p.strip().lower() for p in meta_parts[1:]]:
        raise ValueError("data URI is not base64-encoded")
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise ValueError(f"unsupported media type: {media_type!r}")

    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("corrupt base64 payload") from exc

    if not raw:
        raise ValueError("empty image payload")
    return raw, media_type


def extract_screenshot(audits: dict | None) -> str | None:
    """
    Pulls the final-screenshot data URI out of a Lighthouse `audits` dict,
    returning it only if it is present AND fully valid (decodable, allowed
    media type, sane size). Returns None otherwise — never raises.
    """
    if not isinstance(audits, dict):
        return None

    shot_audit = audits.get("final-screenshot")
    if not isinstance(shot_audit, dict):
        return None

    details = shot_audit.get("details")
    if not isinstance(details, dict):
        return None

    data = details.get("data")
    if not isinstance(data, str) or len(data) > MAX_SCREENSHOT_CHARS:
        return None

    try:
        decode_data_uri(data)  # validate fully now, so corrupt data is never stored
    except ValueError:
        return None
    return data


def describe_screenshot_fields(lighthouse_result) -> list[str]:
    """
    Diagnostic only — human-readable lines describing every screenshot-
    related field in a PageSpeed `lighthouseResult`, WITHOUT printing the
    (huge) image data itself. Used by check_pagespeed_screenshot.py to show
    exactly where a screenshot is (or isn't) in Google's real response.
    """
    if not isinstance(lighthouse_result, dict):
        return ["lighthouseResult is missing or not an object."]

    lines = []
    audits = lighthouse_result.get("audits")
    if not isinstance(audits, dict):
        lines.append("lighthouseResult.audits is missing or not an object.")
        audits = {}

    shot_keys = sorted(k for k in audits if "screenshot" in k.lower())
    lines.append("Audit keys containing 'screenshot': " + (str(shot_keys) if shot_keys else "NONE"))

    for key in shot_keys:
        audit = audits.get(key)
        if not isinstance(audit, dict):
            lines.append("  " + key + ": not an object")
            continue
        details = audit.get("details")
        detail_keys = sorted(details.keys()) if isinstance(details, dict) else None
        data = details.get("data") if isinstance(details, dict) else None
        if isinstance(data, str):
            data_desc = "string, " + str(len(data)) + " chars, starts with " + repr(data[:25])
        else:
            data_desc = type(data).__name__
        lines.append(
            "  " + key
            + ": scoreDisplayMode=" + repr(audit.get("scoreDisplayMode"))
            + ", errorMessage=" + repr(audit.get("errorMessage"))
            + ", details keys=" + str(detail_keys)
            + ", details.data=" + data_desc
        )

    full_page = lighthouse_result.get("fullPageScreenshot")
    if isinstance(full_page, dict):
        inner = full_page.get("screenshot")
        inner_desc = sorted(inner.keys()) if isinstance(inner, dict) else type(inner).__name__
        lines.append(
            "lighthouseResult.fullPageScreenshot: PRESENT, keys=" + str(sorted(full_page.keys()))
            + ", .screenshot=" + str(inner_desc)
        )
    else:
        lines.append("lighthouseResult.fullPageScreenshot: not present")

    usable = extract_screenshot(audits) is not None
    lines.append("extract_screenshot() result: " + ("USABLE screenshot found" if usable else "None (nothing usable)"))
    return lines
