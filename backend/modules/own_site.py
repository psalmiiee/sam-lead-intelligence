"""
Does the saved website address belong to this business, or to somebody else?

Why this exists
---------------
The discovery step often saves a directory listing, a marketplace page or a
chain's store locator as a lead's "website". Measuring those pages is still a
real measurement, but the defect belongs to the directory or the chain, not to
the business you would email. Pitching a shop about a slow page on
visitathensga.com is simply wrong, so the tool has to know the difference.

The answer is a judgement from the address, not a fact, so it is three-state
like every other check in this project:

    True   the host looks like the business's own site
    False  the host or page path clearly belongs to somebody else
    None   cannot tell from the address (never treated as False)

Deliberately conservative: when the name gives no useful token to match, the
answer is None, not False, because a wrong "not theirs" would quietly hide a
good lead.
"""

import re
from urllib.parse import urlparse

# Hosts that are never a business's own website: directories, marketplaces,
# social profiles, review sites and local listing services. Subdomains count,
# so "locations.wafflehouse.com" is matched by "wafflehouse.com" only when the
# full host is listed or the pattern below matches.
DIRECTORY_HOSTS = (
    "visitathensga.com",
    "athensga.com",
    "accgov.com",
    "waze.com",
    "postmates.com",
    "doordash.com",
    "ubereats.com",
    "grubhub.com",
    "yelp.com",
    "yellowpages.com",
    "tripadvisor.com",
    "mapquest.com",
    "foursquare.com",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "pinterest.com",
    "homesandantiques.com",
    "visitsheringham.co.uk",
    "premier-stores.co.uk",
    "carecredit.com",
    "datagemba.com",
    "hospitalgiftshop.com",
    "charitycommission.gov.uk",
    "springpod.com",
    "christiansinbusiness.com",
    "roadtrippers.com",
    "findmenuworld.com",
    "menu-world.com",
    "go4trans.com",
    "motcentre.info",
    "yell.com",
    "thomsonlocal.com",
    "bing.com",
    "google.com",
    "trip.com",
    "booking.com",
    "expedia.com",
    "lawyers.com",
    "avvo.com",
    "justia.com",
    "findlaw.com",
    "healthgrades.com",
    "zocdoc.com",
    "dentistdig.com",
    "mapcarta.com",
    "wanderlog.com",
    "cgmimm.com",
    "manta.com",
    "chamberofcommerce.com",
    "bark.com",
    "houzz.com",
    "angi.com",
    "thumbtack.com",
    "opendi.com",
    "example.com",
)

# Corporate sites of large chains: the page is genuine, but it belongs to head
# office, so a local branch cannot buy a fix for it.
CHAIN_HOSTS = (
    "wafflehouse.com",
    "pepboys.com",
    "maaco.com",
    "carvana.com",
    "rivian.com",
    "hilton.com",
    "mellowmushroom.com",
    "chebahut.com",
    "cvs.com",
    "hollandandbarrett.com",
    "budgens.co.uk",
    "chevronlubricants.com",
    "lostek.com",
    # Franchise and insurance-chain agent pages: an agent cannot fix head
    # office's site, and head office does not buy from a cold email.
    "statefarm.com",
    "allstate.com",
    "allstateagencies.com",
    "nationwide.com",
    "acceptanceinsurance.com",
    "veloxinsurance.com",
)

# Page paths that only exist on listings, locators and profiles.
LOCATOR_PATH_HINTS = (
    "/listing/",
    "/listings/",
    "/store-locator",
    "/locations/",
    "/location/",
    "/directory/",
    "/stores/",
    "/our-stores/",
    "/branches/",
    "/branch/",
    "/place/",
    "/business/",
    "/company/",
    "/profile/",
    "/biz/",
)

# Words that appear in company names but say nothing about a domain.
GENERIC_TOKENS = {
    "the", "and", "of", "for", "llp", "llc", "ltd", "limited", "inc", "incorporated",
    "corp", "corporation", "co", "company", "pc", "pa", "plc", "gmbh", "bv",
    "associates", "associates", "group", "holdings", "partners", "partnership",
    "services", "service", "solutions", "consulting", "consultants",
    "center", "centre", "clinic", "dental", "dentalcare", "orthodontic",
    "hospital", "medical", "health", "care", "pharmacy", "drug", "store", "shop",
    "restaurant", "cafe", "bar", "grill", "pizza", "kitchen", "bakery",
    "law", "lawyers", "attorney", "attorneys", "legal", "firm",
    "auto", "motors", "automotive", "garage", "repair", "tire", "tyres",
    "real", "estate", "realtors", "properties", "property", "leasing", "homes",
    "house", "home", "builders", "construction", "roofing", "plumbing",
    "academy", "college", "university", "school", "institute", "institution",
    "foundation", "society", "association", "federation", "council", "parish",
    "church", "club", "trust", "charity",
    "national", "international", "american", "british", "united", "royal",
    "usa", "us", "uk", "ga",
    "window", "tinting", "express", "station", "centre",
}


def _host(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _host_matches(host: str, domain: str) -> bool:
    """True when the host is that domain or a subdomain of it."""
    return host == domain or host.endswith("." + domain)


def _tokens(company_name: str) -> list[str]:
    parts = re.split(r"[^a-z0-9]+", (company_name or "").lower())
    return [p for p in parts if len(p) >= 4 and p not in GENERIC_TOKENS]


def own_site_verdict(company_name: str, website_url: str | None) -> dict:
    """
    Return {"is_own": True | False | None, "reason": str}.

    The reason is written for the user, in the same plain voice as the rest of
    the tool: it says what was observed, never what it assumes.
    """
    url = (website_url or "").strip()
    if not url:
        return {"is_own": None, "reason": "No saved website address to judge."}

    host = _host(url)
    if not host:
        return {"is_own": None, "reason": "The saved address is not a readable URL."}

    path = (urlparse(url).path or "").lower()

    for domain in DIRECTORY_HOSTS:
        if _host_matches(host, domain):
            return {
                "is_own": False,
                "reason": f"The saved address is a page on {domain}, not a site this business owns.",
            }

    for domain in CHAIN_HOSTS:
        if _host_matches(host, domain):
            return {
                "is_own": False,
                "reason": f"The saved address is the chain's own site ({domain}), run by head office.",
            }

    for hint in LOCATOR_PATH_HINTS:
        if hint in path:
            return {
                "is_own": False,
                "reason": f"The saved address is a '{hint.strip('/')}' page on another company's site.",
            }

    tokens = _tokens(company_name)
    flat_host = host.replace("-", "").replace(".", "")
    matched = [t for t in tokens if t.replace("-", "") in flat_host]
    if matched:
        return {
            "is_own": True,
            "reason": f"The address matches the business name ('{matched[0]}').",
        }

    return {
        "is_own": None,
        "reason": "The address is not a known directory, but the business name does not appear in it either.",
    }


def classify(company_name: str, website_url: str | None) -> tuple[bool | None, str]:
    """Convenience wrapper for the database layer: (is_own, reason)."""
    verdict = own_site_verdict(company_name, website_url)
    return verdict["is_own"], verdict["reason"]
