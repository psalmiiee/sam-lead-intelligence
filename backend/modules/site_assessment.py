"""
Real, measurable website quality checks. No guessing "this looks outdated" —
every finding here is either a number from Google's own API or a directly
observed fact (SSL validity, presence of a viewport meta tag).
"""
import asyncio
import re
import ssl
import socket
from urllib.parse import urlparse

import httpx

from modules.screenshots import extract_screenshot
from modules.site_findings import (
    LIGHTHOUSE_CATEGORIES,
    OFFLINE_STATES,
    extract_category_scores,
    extract_findings,
    extract_additional_findings,
    findings_to_issue_strings,
    merge_findings,
    make_ssl_finding,
    make_site_offline_finding,
)
from modules.urls import normalize_website_url

PAGESPEED_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


async def assess_website(
    website_url: str | None, pagespeed_api_key: str | None = None, request_delay: float = 1.5
) -> dict:
    """
    Returns a dict matching the assessment fields on the Lead model.
    If website_url is None, returns the "no_website" shape without making
    any network calls — that path is the highest-priority signal on its own.
    """
    if not website_url:
        return {
            "has_website": False,
            "performance_score": None,
            "accessibility_score": None,
            "best_practices_score": None,
            "seo_score": None,
            "mobile_friendly": None,
            "has_ssl": None,
            "assessment_issues": ["No website found for this business."],
            "assessment_findings": [
                {
                    "id": "no_website",
                    "label": "No website",
                    "detail": "No website found for this business.",
                    "severity": "high",
                    "category": "no_website",
                    "count": None,
                }
            ],
            "assessment_tool_notes": [],
            "has_viewport": None,
            "website_screenshot": None,
        }

    # One shared definition of "a usable website address". A bare
    # "example.com" gets https:// added; anything that isn't a real
    # http(s) address is refused here rather than mis-reported as a finding.
    normalized = normalize_website_url(website_url)
    if normalized is None:
        raise ValueError(f"Not a valid website address: {website_url!r}")
    website_url = normalized

    # Before anything is measured: does the address answer at all? A site that
    # is gone makes every other check meaningless — and "the site does not
    # load" is the strongest, most verifiable thing this tool can tell an
    # owner, so it gets first claim on the findings.
    reachability = await _check_reachability(website_url)
    if reachability["state"] in OFFLINE_STATES:
        findings, finding_notes = extract_findings({}, reachability=reachability)
        # For offline sites, we want the screenshot (it shows the error page
        # or lack of response). Try to get it from PageSpeed even though other
        # checks won't run.
        offline_screenshot = None
        perf, _ = await _run_pagespeed(website_url, pagespeed_api_key, request_delay)
        if perf is not None:
            offline_screenshot = perf.get("screenshot")
        return {
            "has_website": True,
            "performance_score": None,
            "accessibility_score": None,
            "best_practices_score": None,
            "seo_score": None,
            "mobile_friendly": None,
            "has_ssl": None,
            "has_viewport": None,
            "assessment_issues": findings_to_issue_strings(findings),
            "assessment_findings": findings,
            "assessment_tool_notes": finding_notes,
            "website_screenshot": offline_screenshot,
            "site_reachability": reachability["state"],
        }

    tool_notes: list[str] = list(reachability.get("notes") or [])
    website_screenshot = None
    category_scores = {name: None for name in LIGHTHOUSE_CATEGORIES}
    mobile_friendly = None
    audits: dict = {}

    # Runs in a thread: the TLS check blocks on the network, and this is
    # async code — blocking here would freeze every other request to the
    # server for up to the check's timeout, once per lead during a scan.
    has_ssl = await asyncio.to_thread(_check_ssl, website_url)

    # The project's own raw-HTML check. Still reliable even though Lighthouse
    # has dropped its `viewport` audit, so mobile is genuinely measured here.
    has_viewport, viewport_note = await _check_viewport_meta(website_url, request_delay)

    # PageSpeed needs an API key in practice: Google's shared keyless quota is
    # almost always exhausted (see describe_pagespeed_failure).
    perf, perf_failure = await _run_pagespeed(website_url, pagespeed_api_key, request_delay)
    if perf is not None:
        category_scores = perf["category_scores"]
        audits = perf["audits"]
        mobile_friendly = perf["mobile_friendly"]
        website_screenshot = perf.get("screenshot")
    else:
        # A failed check is a TOOL NOTE, not a finding. It goes into its own
        # field so the UI, the report and the outreach email can all tell
        # "I couldn't check" apart from "I found a problem".
        tool_notes.append(
            perf_failure or "PageSpeed Insights check failed or timed out — assessment is partial."
        )

    findings, finding_notes = extract_findings(
        audits, has_ssl=has_ssl, has_viewport=has_viewport, viewport_note=viewport_note
    )
    tool_notes.extend(finding_notes)

    # Extract additional findings from category scores and other Lighthouse data
    additional_findings = extract_additional_findings(audits, category_scores)
    all_findings = merge_findings(findings, additional_findings)

    # Only keep the screenshot if there are real findings worth showing.
    # Tool notes and clean sites don't warrant a screenshot — the screenshot
    # is a generic mobile viewport capture, not an error screenshot.
    if all_findings:
        has_real_findings = any(f.get("severity") in ("high", "medium") for f in all_findings)
    else:
        has_real_findings = False

    # For offline sites, we DO want the screenshot (it shows the error page)
    if reachability and reachability.get("state") in OFFLINE_STATES:
        has_real_findings = True

    screenshot_to_store = website_screenshot if has_real_findings else None

    return {
        "has_website": True,
        "performance_score": category_scores.get("performance"),
        "accessibility_score": category_scores.get("accessibility"),
        "best_practices_score": category_scores.get("best-practices"),
        "seo_score": category_scores.get("seo"),
        "mobile_friendly": mobile_friendly,
        "has_ssl": has_ssl,
        "has_viewport": has_viewport,
        "assessment_issues": findings_to_issue_strings(all_findings),
        "assessment_findings": all_findings,
        "assessment_tool_notes": tool_notes,
        "website_screenshot": screenshot_to_store,
    }


# Reasons a certificate "fails" that are actually OUR trust store being out of
# date, not the site being broken. Windows ships a small, stale root store, so
# Python's create_default_context() does not know about many perfectly valid
# issuers. Treating that as a finding told the user that rivian.com,
# hollandandbarrett.com and budgens.co.uk had "self-signed" certificates —
# all false. A certificate we cannot verify locally is "couldn't tell", not
# "broken".
_TRUST_STORE_FAILURES = (
    "unable to get local issuer certificate",
    "self-signed certificate in certificate chain",
    "self signed certificate in certificate chain",
    "unable to get issuer certificate",
)


def _ssl_context() -> ssl.SSLContext:
    """
    A verification context backed by certifi's CA bundle when it is available.

    This is the actual fix for the false "no SSL" findings: the app had
    certifi installed all along but was using Windows' own trust store, which
    does not contain the Let's Encrypt / Cloudflare roots that most of these
    small-business sites use. Falls back to the default store (with the
    trust-store caveat handled in _check_ssl) if certifi is missing.
    """
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        # No certifi, or an unreadable bundle: still checkable, just with a
        # trust store we must be more careful about interpreting.
        return ssl.create_default_context()


async def _check_reachability(website_url: str, timeout: float = 10.0) -> dict:
    """
    Opens the address once, exactly as a visitor would, and says what happened.

    Returns {"state", "status", "notes"} where state is one of:

      up          - the site answered (any status under 500; a 403 means it is
                    up and simply refuses automated clients)
      server_error- the site answered with a 5xx: it is up but broken
      dns_missing - the domain does not resolve. The site is gone everywhere,
                    not just from this computer.
      refused     - the domain resolves but nothing is listening, so the
                    server is down or the hosting has lapsed.
      timeout     - no answer. Deliberately NOT a finding: a slow site and a
                    dead one look identical from here.
      unknown     - some other transport failure. Also not a finding.
    """
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "LeadGenTool/1.0 (+compliance-contact)"},
        ) as client:
            resp = await client.get(website_url)
        if resp.status_code >= 500:
            return {
                "state": "server_error",
                "status": resp.status_code,
                "notes": [
                    f"The site answered HTTP {resp.status_code}, so only part of it could be checked."
                ],
            }
        return {"state": "up", "status": resp.status_code, "notes": []}
    except httpx.TimeoutException:
        return {
            "state": "timeout",
            "status": None,
            "notes": [
                "The site did not answer within 10 seconds — it may be slow or offline, "
                "and that could not be decided from this computer."
            ],
        }
    except httpx.ConnectError as exc:
        message = str(exc).lower()
        if "getaddrinfo" in message or "name or service" in message or "nodename" in message:
            return {"state": "dns_missing", "status": None, "notes": []}
        return {"state": "refused", "status": None, "notes": []}
    except httpx.RequestError as exc:
        return {
            "state": "unknown",
            "status": None,
            "notes": [f"The site could not be opened ({type(exc).__name__}), so nothing was measured."],
        }


def _check_ssl(
    website_url: str,
    port: int = 443,
    context: ssl.SSLContext | None = None,
    timeout: float = 6.0,
) -> bool | None:
    """
    Does this host serve HTTPS with a certificate that actually verifies?

      True  - the TLS handshake succeeded and the certificate verified for this host
      False - HTTPS is definitively broken or absent: the certificate is expired or
              issued for a different hostname, the server rejected the TLS
              handshake, or nothing is listening on port 443
      None  - we couldn't tell. Timeouts, DNS failures, connection resets — AND a
              certificate we could not verify because our own trust store lacks the
              root. None is NOT evidence of a problem and must never be reported as one.

    Deliberately ignores the URL's own scheme: a site saved as http://... may
    serve HTTPS perfectly well, and judging it by how its address happened to
    be written would be a false claim. (port/context exist so this can be
    tested against a real local TLS server.)
    """
    host = urlparse(website_url).hostname
    if not host:
        return None

    ctx = context or _ssl_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host):
                return True
    except ssl.SSLCertVerificationError as exc:
        # Expired / wrong hostname / untrusted issuer is a real finding. Not
        # knowing the issuer because our root store is outdated is not.
        message = str(getattr(exc, "verify_message", "") or exc).lower()
        if any(marker in message for marker in _TRUST_STORE_FAILURES):
            return None
        return False
    except (ssl.SSLEOFError, ssl.SSLZeroReturnError):
        return None  # connection dropped mid-handshake: ambiguous, not proof of a bad certificate
    except ssl.SSLError:
        return False  # handshake rejected / the server doesn't speak TLS on this port
    except ConnectionRefusedError:
        return False  # nothing is listening on 443, so there is no HTTPS
    except OSError:
        return None  # timeout, DNS failure, reset, unreachable...


async def _check_viewport_meta(website_url: str, request_delay: float) -> tuple[bool | None, str | None]:
    """
    Reads the raw HTML and looks for the viewport meta tag.

    Returns (has_viewport, note). `note` is None when the check actually ran,
    and otherwise says WHY no page could be read — because "could not be read"
    on its own hides three very different situations: the site refuses
    automated clients (403), the saved address is dead (404, or the host no
    longer resolves), or the site simply did not answer. The first is not a
    fact about the business at all, and the user cannot tell them apart
    without being told which one happened.

    Never raises: a failure here is "we do not know", never "the site is bad".
    """
    try:
        async with httpx.AsyncClient(
            timeout=10.0, follow_redirects=True, headers={"User-Agent": "LeadGenTool/1.0 (+compliance-contact)"}
        ) as client:
            resp = await client.get(website_url)
        await asyncio.sleep(request_delay)
        if resp.status_code == 200:
            return bool(re.search(r'<meta[^>]+name=["\']viewport["\']', resp.text, re.IGNORECASE)), None
        if resp.status_code in (401, 403, 429):
            why = " (the site refuses automated checks, so nothing about its mobile view was measured)"
        elif resp.status_code in (404, 410):
            why = " (the saved address no longer exists)"
        else:
            why = ""
        return None, (
            f"Mobile viewport tag could not be read — the page answered HTTP {resp.status_code}{why}."
        )
    except httpx.TimeoutException:
        return None, "Mobile viewport tag could not be read — the site did not answer within 10 seconds."
    except httpx.ConnectError as exc:
        if "getaddrinfo" in str(exc).lower() or "name or service" in str(exc).lower():
            return None, "Mobile viewport tag could not be read — the saved address does not resolve."
        return None, "Mobile viewport tag could not be read — the connection was refused or reset."
    except httpx.RequestError as exc:
        return None, f"Mobile viewport tag could not be read — {type(exc).__name__} while fetching the page."


def _one_line(text: str, limit: int = 240) -> str:
    """Google's messages can be long and contain newlines; issues are one line each."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _google_error_message(resp: httpx.Response) -> str:
    """Google's own explanation from an error body ("error.message"), or "" — never raises."""
    try:
        data = resp.json()
    except ValueError:
        return ""
    error = data.get("error") if isinstance(data, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    return message.strip() if isinstance(message, str) else ""


_DETAIL_RE = re.compile(r"net::[A-Z0-9_]+|\(([A-Z][A-Z0-9_]{2,})\)")


def _lighthouse_detail(message: str, code: str | None = None) -> str:
    """Pulls the useful detail out of a Lighthouse message ("net::ERR_…" or "(NO_FCP)")."""
    match = _DETAIL_RE.search(message or "")
    if match:
        return match.group(1) or match.group(0)
    return code or ""


def _describe_lighthouse_error(message: str, code: str | None = None) -> str:
    """
    Google ran Lighthouse and the TEST OF THAT ONE SITE failed, e.g.
    "Lighthouse returned error: FAILED_DOCUMENT_REQUEST … (net::ERR_CONNECTION_FAILED)".

    The request was authenticated (Google ran the test), so this is never an
    API-key problem. Saying "rejected your API key" here — as the old code did
    for every HTTP 400 — sends the user to fix something that isn't broken.
    """
    upper = f"{message or ''} {code or ''}".upper()
    detail = _lighthouse_detail(message, code)
    detail_text = f" (Google's detail: {detail})" if detail else ""

    if "NO_FCP" in upper:
        return (
            f"PageSpeed Insights loaded this page but it painted no content{detail_text}, so it could not be measured. "
            "A page that renders blank for Google's test browser is a site problem — "
            "not a problem with your API key."
        )
    if any(
        marker in upper
        for marker in (
            "ERR_CONNECTION",
            "ERR_NAME_NOT_RESOLVED",
            "ERR_ADDRESS_UNREACHABLE",
            "ERR_CERT",
            "ERR_HTTP",
            "ERR_TIMED_OUT",
            "FAILED_DOCUMENT_REQUEST",
        )
    ):
        return (
            f"PageSpeed Insights could not load this site{detail_text}. "
            "It was unreachable, refused the connection, blocks automated visitors, or the saved address "
            "is wrong — a finding about the site, not a problem with your API key."
        )
    return (
        f"PageSpeed Insights could not complete its test of this site{detail_text}. "
        "That is a site-specific failure, not a problem with your API key."
    )


def describe_pagespeed_failure(status_code: int, has_key: bool, google_message: str = "") -> str:
    """
    Turns a failed PageSpeed call into a message that says what actually
    happened and what to do. Google's own explanation is read FIRST, because
    the same HTTP 400 means "API key not valid" for one request and "I couldn't
    load this website" for another. Blaming the key for the second case is a
    false claim the user can't resolve by changing the key.

    Every message starts with "PageSpeed Insights" on purpose: outreach.py's
    TOOL_NOTE_PREFIXES uses that prefix to keep these notes out of
    prospect-facing email.
    """
    message = (google_message or "").strip()
    lower = message.lower()

    # Lighthouse errors mean Google authenticated the request and failed on
    # this particular site — never the key.
    if "lighthouse returned error" in lower or "lighthouseerror" in lower or "no_fcp" in lower:
        return _describe_lighthouse_error(message)

    if "api key not valid" in lower or "api_key_invalid" in lower or "api key expired" in lower:
        return (
            f"PageSpeed Insights rejected your API key (HTTP {status_code}): Google says it is not valid. "
            "Copy the key again in Config → PageSpeed Insights, save, then Re-run Assessment."
        )
    if "has not been used in project" in lower or "service_disabled" in lower or "it is disabled" in lower:
        return (
            "PageSpeed Insights is not enabled for your API key's Google Cloud project. "
            "In Google Cloud, open APIs & Services → Library, enable \"PageSpeed Insights API\", "
            "wait a minute, then Re-run Assessment."
        )
    if status_code == 429 or "quota" in lower:
        if not has_key:
            return (
                "PageSpeed Insights was skipped: Google's shared keyless quota is exhausted. "
                "Add a free PageSpeed API key in Config, then click Re-run Assessment."
            )
        return (
            "PageSpeed Insights quota exceeded for your API key (it resets daily). "
            "Try Re-run Assessment later."
        )
    if status_code == 403 or "permission" in lower or "forbidden" in lower:
        return (
            f"PageSpeed Insights refused the request (HTTP {status_code}). "
            "Check that the key in Config belongs to a Google Cloud project with the "
            "PageSpeed Insights API enabled."
        )
    if message:
        what = (
            "PageSpeed Insights could not measure this page — assessment is partial."
            if status_code == 200
            else f"PageSpeed Insights returned HTTP {status_code} — assessment is partial."
        )
        return f"{what} Google said: {_one_line(message)}"
    return f"PageSpeed Insights returned HTTP {status_code} — assessment is partial."


async def _run_pagespeed(
    website_url: str, pagespeed_api_key: str | None, request_delay: float
) -> tuple[dict | None, str | None]:
    """Returns (result, None) on success, or (None, user-facing reason) on failure.

    ALL FOUR Lighthouse categories are requested in this one call. The previous
    version asked for PERFORMANCE only and discarded accessibility, best
    practices and SEO — three of the four carefully calculated scores Google
    was already returning, at no extra request cost.
    """
    params = {
        "url": website_url,
        "strategy": "mobile",
        "category": list(LIGHTHOUSE_CATEGORIES),
    }
    if pagespeed_api_key:
        params["key"] = pagespeed_api_key

    # 90s: a real PageSpeed run commonly takes 10-40s, so a short timeout
    # would fail slow sites even with a valid key.
    # A timeout and a connection failure are different problems: the first is
    # Google's test taking too long, the second is this computer not reaching
    # Google at all. "Timed out" for both hid which one to fix.
    async with httpx.AsyncClient(timeout=90.0) as client:
        try:
            resp = await client.get(PAGESPEED_URL, params=params)
        except httpx.TimeoutException:
            return None, (
                "PageSpeed Insights did not answer within 90 seconds — Google's test timed out. "
                "That is a timeout, not a finding about the site; try Re-run Assessment."
            )
        except httpx.ConnectError:
            return None, (
                "PageSpeed Insights could not be reached from this computer (connection or DNS problem), "
                "so Google never tested the site. Check your internet connection, then Re-run Assessment."
            )
        except httpx.RequestError:
            return None, (
                "PageSpeed Insights failed before Google answered, so the site itself was not tested. "
                "Try Re-run Assessment."
            )

    await asyncio.sleep(request_delay)

    if resp.status_code != 200:
        return None, describe_pagespeed_failure(
            resp.status_code, bool(pagespeed_api_key), _google_error_message(resp)
        )

    try:
        data = resp.json()
    except ValueError:
        return None, "PageSpeed Insights returned a response this tool could not read — assessment is partial."

    # Google reports some failed runs inside an HTTP 200 as {"error": {...}}.
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict) and error.get("message"):
        return None, describe_pagespeed_failure(200, bool(pagespeed_api_key), str(error["message"]))

    lighthouse = data.get("lighthouseResult") if isinstance(data, dict) else None
    if not isinstance(lighthouse, dict):
        return None, (
            "PageSpeed Insights returned no Lighthouse result for this site — assessment is partial. "
            "This is a site-specific failure, not a problem with your API key."
        )

    category_scores = extract_category_scores(lighthouse)

    # A run that produced no score at all still may carry runtimeError, which
    # says why. Any one category is enough to be worth keeping — the old code
    # bailed out unless *performance* specifically had a score.
    if all(value is None for value in category_scores.values()):
        runtime_error = lighthouse.get("runtimeError")
        if isinstance(runtime_error, dict) and (runtime_error.get("message") or runtime_error.get("code")):
            return None, _describe_lighthouse_error(
                str(runtime_error.get("message") or ""), str(runtime_error.get("code") or "")
            )
        return None, (
            "PageSpeed Insights returned no scores for this site — assessment is partial. "
            "The site may not have been measurable by Google; try Re-run Assessment."
        )

    audits = lighthouse.get("audits", {})
    if not isinstance(audits, dict):
        audits = {}

    # mobile_friendly stays tied to Lighthouse's own viewport audit. That audit
    # is absent from the current PageSpeed, so this will normally be None — and
    # None is the honest answer. The project's own raw-HTML viewport check
    # (_check_viewport_meta) still measures this properly; see assess_website.
    mobile_friendly = None
    viewport_audit = audits.get("viewport")
    if isinstance(viewport_audit, dict):
        mobile_friendly = viewport_audit.get("score") == 1

    # Defensive by design — see modules/screenshots.py. None just means
    # "no usable screenshot this time"; it never raises.
    screenshot = extract_screenshot(audits)

    return {
        "category_scores": category_scores,
        "audits": audits,
        "mobile_friendly": mobile_friendly,
        "screenshot": screenshot,
    }, None
