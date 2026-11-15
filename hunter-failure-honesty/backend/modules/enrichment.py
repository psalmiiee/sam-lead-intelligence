"""
Contact enrichment.

Email discovery uses Hunter.io's domain-search endpoint (ToS-compliant,
built for exactly this). Decision-maker *names* are deliberately NOT
automated: this tool does not scrape LinkedIn, which actively pursues legal
action against scraping. Instead it generates a search URL for a human to
check manually and fills the name in via the dashboard's edit form. This is
a stated limitation, not a gap to "fix" by adding a scraper.
"""
import asyncio
from urllib.parse import quote_plus, urlparse

import httpx

HUNTER_DOMAIN_SEARCH_URL = "https://api.hunter.io/v2/domain-search"


class EnrichmentNotConfigured(Exception):
    pass


class EnrichmentFailed(Exception):
    """
    Hunter could not be asked — a network problem, a rejected key, an
    exhausted quota — so we do NOT know whether the domain has emails.

    This is deliberately distinct from returning []: an empty list means
    "Hunter looked and there are none", which is a real 'no'. The project
    rule is that "I don't know" must never look like "no", so a failed
    lookup raises instead of quietly coming back empty.
    """


def describe_hunter_failure(status_code: int, payload: dict | None) -> str:
    """
    Turn Hunter's reply into one sentence naming the real cause.

    Hunter reports its own errors in the JSON body ({"errors": [{"id", "code",
    "details"}]}) and may do so on a non-200 status. Its own words are used
    first, because guessing from the status code is how the old PageSpeed code
    ended up blaming the API key for a site-specific failure.
    """
    if payload:
        errors = payload.get("errors")
        if isinstance(errors, list) and errors:
            first = errors[0] or {}
            details = first.get("details") or first.get("code") or "no details given"
            error_id = first.get("id")
            hint = _HUNTER_ERROR_HINTS.get(error_id)
            if hint:
                return f"Hunter rejected the lookup ({details}). {hint}"
            return f"Hunter rejected the lookup ({details})."

    if status_code == 401:
        return (
            "Hunter rejected the API key (401 Unauthorized). "
            "Check the Hunter API Key on the Config screen."
        )
    if status_code == 403:
        return (
            "Hunter refused the request (403 Forbidden). "
            "Your plan may not include domain search, or the key lacks that permission."
        )
    if status_code == 429:
        return (
            "Hunter's rate limit or monthly search quota has been reached (429). "
            "Wait for the quota to reset or check hunter.io/api-keys."
        )
    if status_code >= 500:
        return f"Hunter is having a problem on its side (HTTP {status_code}). Try again later."
    return f"Hunter answered with HTTP {status_code} instead of a result."


# Hunter's documented error ids, in its own words.
# "authentication_failed" is the one Hunter actually sends for a rejected key
# — confirmed against the live API on 2026-11-15 with check_hunter.py --badkey.
_HUNTER_ERROR_HINTS = {
    "authentication_failed": (
        "Hunter does not recognise that API key. Copy it again from hunter.io/api-keys "
        "onto the Config screen."
    ),
    "api_key_missing": "No API key was sent.",
    "api_key_not_found": "That API key does not exist. Copy it again from hunter.io/api-keys.",
    "api_key_invalid": "That API key is not valid. Copy it again from hunter.io/api-keys.",
    "api_key_disabled": "That API key has been disabled.",
    "api_key_unauthorized": "That API key is not authorised for this request.",
    "not_enough_credits": "Your Hunter account has no credits left. Check hunter.io/api-keys.",
    "plan_invalid": "Your Hunter plan does not allow this request.",
    "no_access": "Your Hunter account cannot access this resource.",
    "limit_exceeded": "Hunter's rate limit was hit. Try again in a minute.",
    "throttled": "Hunter is throttling requests to the key. Try again in a minute.",
    "domain_required": "No domain was sent to Hunter.",
    "invalid_domain": "Hunter rejected that domain as invalid.",
    "too_many_requests": "Too many requests to Hunter at once. Try again in a minute.",
}


def linkedin_search_url(company_name: str) -> str:
    query = quote_plus(f"{company_name} owner OR founder OR manager")
    return f"https://www.linkedin.com/search/results/people/?keywords={query}"


async def find_company_emails(
    website_url: str | None, hunter_api_key: str | None, request_delay: float = 1.5
) -> list[dict]:
    """
    Returns a list of {"email": str, "verified": bool} found on the domain.

    [] means Hunter looked and genuinely has no emails for the domain — a real
    'no'. Raises EnrichmentNotConfigured when no key is set, and EnrichmentFailed
    when Hunter could not be asked at all, so a failure never reaches the caller
    looking like "no emails".
    """
    if not website_url:
        return []

    if not hunter_api_key:
        raise EnrichmentNotConfigured(
            "Hunter.io API key is not set. Add it on the Config screen to enable email discovery."
        )

    domain = urlparse(website_url).hostname
    if not domain:
        return []

    params = {"domain": domain, "api_key": hunter_api_key, "limit": 5}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(HUNTER_DOMAIN_SEARCH_URL, params=params)
    except httpx.TimeoutException as exc:
        raise EnrichmentFailed(
            "Hunter did not answer within 15 seconds, so we don't know whether this domain "
            "has emails. This is a connection problem, not a key problem — try again."
        ) from exc
    except httpx.HTTPError as exc:
        raise EnrichmentFailed(
            f"Could not reach Hunter ({type(exc).__name__}), so we don't know whether this "
            "domain has emails. Check your internet connection and try again."
        ) from exc

    await asyncio.sleep(request_delay)

    # Hunter can report an error in the body even with a 200, so the body is
    # read before the status is judged.
    try:
        payload = resp.json()
    except ValueError:
        payload = None

    if resp.status_code != 200:
        raise EnrichmentFailed(describe_hunter_failure(resp.status_code, payload))

    if payload is None:
        raise EnrichmentFailed(
            "Hunter's reply could not be read as JSON, so we don't know whether this "
            "domain has emails. Try again later."
        )

    if payload.get("errors"):
        raise EnrichmentFailed(describe_hunter_failure(resp.status_code, payload))

    data = payload.get("data", {})
    emails = []
    for entry in data.get("emails", []):
        emails.append(
            {
                "email": entry.get("value"),
                "verified": entry.get("verification", {}).get("status") == "valid",
                "first_name": entry.get("first_name"),
                "last_name": entry.get("last_name"),
                "position": entry.get("position"),
            }
        )
    return emails
