"""
Business discovery via LocationIQ — chosen after Google Places (New)
removed its free tier (Feb 2025) and now requires a paid subscription.
LocationIQ's free tier (5,000 requests/day) needs no card.

Real trade-off, stated plainly: this data comes from OpenStreetMap via
LocationIQ. The Nearby POI search itself returns only name, address, and
coordinates — no phone, website, or socials. This module makes a SECOND
pass (the Lookup API) to pull OpenStreetMap's "extratags" for each result,
which sometimes include website/phone/email/social links IF the original
map contributor added them. This is real data when present, not a
guarantee — OSM's coverage of contact details varies a lot, especially for
small local businesses, and most results will still come back with
nothing. Never fabricate a value here when Lookup has none.

Three-step process:
  1. Geocode the city name to lat/lon (Search API).
  2. Find businesses near that point matching the industry (Nearby POI API).
  3. Look up extra tags (website/phone/socials) for each result found,
     batched 3-at-a-time — LocationIQ's Lookup endpoint caps at 3 IDs
     per request.
"""
import asyncio

import httpx

from modules.urls import normalize_website_url

SEARCH_URL = "https://us1.locationiq.com/v1/search"
NEARBY_URL = "https://us1.locationiq.com/v1/nearby"
LOOKUP_URL = "https://us1.locationiq.com/v1/lookup"
LOOKUP_BATCH_SIZE = 3  # LocationIQ's own cap — see Lookup API docs

OSM_TYPE_PREFIX = {"node": "N", "way": "W", "relation": "R"}

COUNTRY_CODES = {
    "US": "us",
    "NL": "nl",
    "GB": "gb",  # United Kingdom — ISO code is GB, not UK
    "CA": "ca",
    "DE": "de",
    "CH": "ch",
    "AU": "au",
    "AE": "ae",
}

# Maps our fixed industries to LocationIQ/OSM "tag" values for the Nearby
# POI endpoint. Where no single built-in simple tag fits, we use the
# key:value format (see LocationIQ's Nearby POI docs) to combine several.
INDUSTRY_TAG_MAP = {
    "retail": "shop:*",
    "professional services": "office:*",
    "hospitality": "tourism:hotel,amenity:restaurant",
    "healthcare": "amenity:hospital,amenity:pharmacy,amenity:doctors,amenity:dentist",
    "automotive": "cardealer,shop:car_repair",
    "construction & home services": "craft:electrician,craft:plumber,craft:carpenter,shop:hardware",
    "beauty & wellness": "shop:hairdresser,shop:beauty,leisure:spa",
    "fitness & recreation": "leisure:fitness_centre,leisure:bowling_alley",
    "real estate": "office:estate_agent",
    "food & beverage": "amenity:cafe,shop:bakery,shop:confectionery",
    "pet services": "shop:pet,amenity:veterinary",
    "financial services": "office:financial,office:insurance",
    "education & training": "amenity:driving_school,office:educational_institution",
}

SEARCH_RADIUS_METERS = 20000  # 20km around the city center — LocationIQ's max is 30000


class DiscoveryNotConfigured(Exception):
    pass


class DiscoveryRequestFailed(Exception):
    pass


async def discover_businesses(
    industry: str,
    city: str,
    country: str,
    api_key: str | None,
    request_delay: float = 1.5,
    max_results: int = 20,
) -> list[dict]:
    if not api_key:
        raise DiscoveryNotConfigured(
            "LocationIQ API key is not set. Add it on the Config screen to enable discovery."
        )

    country_code = COUNTRY_CODES.get(country.upper())
    if not country_code:
        raise ValueError(f"Unsupported country code: {country}. Expected one of {list(COUNTRY_CODES)}.")

    tag = INDUSTRY_TAG_MAP.get(industry)
    if not tag:
        raise ValueError(f"Unsupported industry: {industry}. Expected one of {list(INDUSTRY_TAG_MAP)}.")

    lat, lon = await _geocode_city(city, country_code, api_key, request_delay)

    # Fetch the LARGEST pool LocationIQ allows (50), not just max_results —
    # most candidates get filtered out below for having no real contact
    # info at all, so starting from a bigger pool is what actually lets us
    # hand back close to the number of USABLE leads requested, instead of
    # silently returning far fewer after filtering a too-small batch.
    raw_results = await _nearby_search(lat, lon, tag, api_key, request_delay, max_results=50)

    candidates = []
    for item in raw_results:
        name = item.get("name")
        if not name:
            continue  # unnamed OSM nodes aren't useful leads
        candidates.append(item)

    extratags_by_ref = await _lookup_extratags(candidates, api_key, request_delay)

    results = []
    for item in candidates:
        # str()-wrap osm_id on both sides of this lookup — Nearby and Lookup
        # have been observed to format osm_id differently (string vs int)
        # in their own documentation examples, and a type mismatch here
        # would silently drop real enrichment data without ever erroring.
        osm_ref = (item.get("osm_type"), str(item.get("osm_id")))
        extratags = extratags_by_ref.get(osm_ref, {})

        # Real data when present, honestly None when not — never guessed.
        # Cleaned the same way as a typed-in address. An unusable value (e.g.
        # a malformed or private-network address in the map data) becomes None,
        # so it also stops counting as "contact info" for the filter below.
        website = normalize_website_url(extratags.get("website") or extratags.get("contact:website"))
        phone = extratags.get("phone") or extratags.get("contact:phone")
        social_profiles = {}
        for key, tag_name in [
            ("linkedin", "contact:linkedin"),
            ("facebook", "contact:facebook"),
            ("instagram", "contact:instagram"),
            ("twitter", "contact:twitter"),
        ]:
            if extratags.get(tag_name):
                social_profiles[key] = extratags[tag_name]

        # Only keep businesses with SOME real way to reach them — a lead
        # with no phone, no website, and no social link isn't actionable,
        # and surfacing it just wastes time checking something you can't
        # follow up on. This is why we fetch the full 50-result pool above
        # rather than just `max_results` — filtering a small batch down
        # would leave you with far fewer usable leads than you asked for.
        if not (phone or website or social_profiles):
            continue

        results.append(
            {
                "company_name": item["name"],
                "address": item.get("display_name"),
                "phone": phone,
                "website_url": website,
                "social_profiles": social_profiles,
                "google_place_id": f"osm_{item.get('osm_type')}_{item.get('osm_id')}",  # reused generic dedupe key
                "industry": industry,
                "country": country.upper(),
                "city": city,
            }
        )

        if len(results) >= max_results:
            break

    return results


async def _lookup_extratags(
    candidates: list[dict], api_key: str, request_delay: float
) -> dict[tuple[str, str], dict]:
    """
    Batched Lookup calls (3 IDs at a time, LocationIQ's own limit) to pull
    OpenStreetMap's extratags for each discovered place. Returns a dict
    keyed by (osm_type, osm_id) -> extratags dict. A place with no useful
    tags simply won't appear in the result — callers must treat a missing
    key the same as "nothing found", not an error.
    """
    refs = []
    for item in candidates:
        osm_type = item.get("osm_type")
        osm_id = item.get("osm_id")
        prefix = OSM_TYPE_PREFIX.get(osm_type)
        if prefix and osm_id:
            refs.append((osm_type, str(osm_id), f"{prefix}{osm_id}"))

    results: dict[tuple[str, str], dict] = {}

    for i in range(0, len(refs), LOOKUP_BATCH_SIZE):
        batch = refs[i : i + LOOKUP_BATCH_SIZE]
        osm_ids_param = ",".join(ref[2] for ref in batch)
        params = {
            "key": api_key,
            "osm_ids": osm_ids_param,
            "format": "json",
            "extratags": 1,
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.get(LOOKUP_URL, params=params)
            except httpx.RequestError:
                # Enrichment is a bonus pass — a network hiccup here
                # shouldn't fail the whole discovery scan. Those leads
                # just end up with no extra tags, same as "nothing found".
                await asyncio.sleep(request_delay)
                continue

        await asyncio.sleep(request_delay)

        if resp.status_code != 200:
            continue

        try:
            batch_results = resp.json()
        except ValueError:
            continue
        if not isinstance(batch_results, list):
            batch_results = [batch_results]

        for place in batch_results:
            osm_type = place.get("osm_type")
            osm_id = str(place.get("osm_id")) if place.get("osm_id") is not None else None
            if osm_type and osm_id:
                results[(osm_type, osm_id)] = place.get("extratags") or {}

    return results


async def _geocode_city(city: str, country_code: str, api_key: str, request_delay: float) -> tuple[float, float]:
    params = {
        "key": api_key,
        "q": city,
        "format": "json",
        "countrycodes": country_code,
        "limit": 1,
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(SEARCH_URL, params=params)
        except httpx.RequestError as exc:
            raise DiscoveryRequestFailed(f"Network error calling LocationIQ Search API: {exc}") from exc

    await asyncio.sleep(request_delay)

    if resp.status_code != 200:
        raise DiscoveryRequestFailed(
            f"LocationIQ Search API returned {resp.status_code}: {resp.text[:300]}"
        )

    data = resp.json()
    if not data:
        raise DiscoveryRequestFailed(f"Could not find a location for city: {city!r}")

    return float(data[0]["lat"]), float(data[0]["lon"])


async def _nearby_search(
    lat: float, lon: float, tag: str, api_key: str, request_delay: float, max_results: int
) -> list[dict]:
    params = {
        "key": api_key,
        "lat": lat,
        "lon": lon,
        "tag": tag,
        "radius": SEARCH_RADIUS_METERS,
        "limit": min(max_results, 50),  # LocationIQ's Nearby API caps at 50
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(NEARBY_URL, params=params)
        except httpx.RequestError as exc:
            raise DiscoveryRequestFailed(f"Network error calling LocationIQ Nearby API: {exc}") from exc

    await asyncio.sleep(request_delay)

    if resp.status_code != 200:
        raise DiscoveryRequestFailed(
            f"LocationIQ Nearby API returned {resp.status_code}: {resp.text[:300]}"
        )

    return resp.json()
