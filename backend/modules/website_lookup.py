"""
Find a business website on the open web, for leads where discovery saved
no URL at all. Uses Brave Search's official API — no scraping, no invented
domains. A candidate is only returned when the result actually matches the
business name AND survives the normal website assessment afterwards.

This module never writes to the database and never claims a site works:
it returns a candidate URL or None. routers/leads.py decides what to save.
"""
import re
from urllib.parse import urlparse

import httpx

from modules.urls import normalize_website_url

SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"

# Directory/social results are not the business's own website. Keeping them
# out avoids "finding" a Facebook page and calling it a company site.
BLOCKED_HOST_PARTS = (
    "facebook.com", "linkedin.com", "instagram.com", "twitter.com", "x.com",
    "youtube.com", "tiktok.com", "yelp.", "yellowpages.", "yp.com",
    "google.", "bing.", "duckduckgo.", "wikipedia.", "tripadvisor.",
    "amazon.", "ebay.", "glassdoor.", "indeed.", "mapquest.", "osm.org",
    "openstreetmap.org", "locationiq.com", "whitepages.", "manta.com",
    "opencorporates.", "bloomberg.", "chamberofcommerce.", "bbb.org",
)

# Generic words add noise to a hostname match ("The Law Group" etc.).
GENERIC_WORDS = {
    "the", "and", "of", "inc", "llc", "ltd", "plc", "corp", "company",
    "group", "services", "service", "solutions", "consulting", "office",
    "law", "llp", "pc", "co", "uk", "com", "net", "org", "business",
}


class SearchNotConfigured(Exception):
    pass


class SearchFailed(Exception):
    pass


def _name_tokens(company_name: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]{4,}", (company_name or "").lower())
    return [t for t in tokens if t not in GENERIC_WORDS]


def _score_result(result: dict, company_name: str, tokens: list[str]) -> int:
    url = normalize_website_url(result.get("url"))
    if not url:
        return 0
    host = (urlparse(url).hostname or "").lower()
    if any(part in host for part in BLOCKED_HOST_PARTS):
        return 0
    # A full-name match in a review-site TITLE is not evidence that the result
    # is this business's own website. The hostname must match a name token too.
    host_hits = [token for token in tokens if token in host]
    if not host_hits:
        return 0
    title = (result.get("title") or "").lower()
    score = 3 * len(host_hits)
    for token in tokens:
        if token in title:
            score += 1
    return score

async def _brave_search(client: httpx.AsyncClient, query: str, api_key: str) -> list[dict]:
    params = {"q": query, "count": 10}
    headers = {"X-Subscription-Token": api_key, "Accept": "application/json"}
    try:
        resp = await client.get(SEARCH_URL, params=params, headers=headers)
    except httpx.RequestError as exc:
        raise SearchFailed(f"Network error calling Brave Search: {exc}") from exc
    if resp.status_code in (401, 403):
        raise SearchFailed("Brave Search rejected the API key (401/403). Check it on the Config screen.")
    if resp.status_code == 429:
        raise SearchFailed("Brave Search quota reached (429). Try again later.")
    if resp.status_code != 200:
        raise SearchFailed(f"Brave Search returned {resp.status_code}: {resp.text[:200]}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise SearchFailed("Brave Search returned a response that was not JSON.") from exc
    results = (data.get("web") or {}).get("results") or []
    return [r for r in results if isinstance(r, dict)]


async def find_website(
    company_name: str,
    city: str | None,
    country: str | None,
    api_key: str | None,
) -> str | None:
    """
    Return a plausible website URL for this business, or None when the search
    has no result that matches. Errors are raised distinctly so the caller can
    tell "no match" from "the search API is broken / not configured".

    Tries a few query shapes (strict first) because some searches return nothing
    for overly strict phrasing; pacing remains the batch caller's responsibility.
    """
    if not api_key:
        raise SearchNotConfigured(
            "Brave Search API key is not set. Add it on the Config screen to look up "
            "websites for leads that have no saved address."
        )
    name = (company_name or "").strip()
    if not name:
        return None
    city_s = (city or "").strip()
    country_s = (country or "").strip()
    queries: list[str] = []
    q1 = " ".join(part for part in (f'"{name}"', city_s, country_s) if part).strip()
    if q1:
        queries.append(q1)
    if city_s or country_s:
        q2 = " ".join(part for part in (f'"{name}"', city_s) if part).strip()
        if q2 and q2 not in queries:
            queries.append(q2)
    if city_s:
        q3 = f"{name} {city_s}".strip()
        if q3 and q3 not in queries:
            queries.append(q3)
    q4 = name
    if q4 and q4 not in queries:
        queries.append(q4)
    q5 = f"{name} {city_s} website".strip() if city_s else f"{name} website"
    if q5 and q5 not in queries:
        queries.append(q5)
    async with httpx.AsyncClient(timeout=15.0) as client:
        tokens = _name_tokens(name)
        for query in queries:
            results = await _brave_search(client, query, api_key)
            best, best_score = None, 0
            for result in results:
                score = _score_result(result, name, tokens)
                if score > best_score:
                    best, best_score = result, score
            if best and best_score >= 2:
                return normalize_website_url(best["url"])
    return None
