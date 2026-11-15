"""
One place that turns "whatever someone typed or an OpenStreetMap contributor
tagged" into a clean, checkable website address — or None if it isn't one.

Why this exists: every check in the assessment (SSL, viewport, PageSpeed)
needs a real http(s) URL. A bare "example.com" — the most natural thing to
type — used to fall through as "no valid SSL". Centralising this means
every entry point (manual entry, discovery, reassessment) agrees on what a
valid address is.

No third-party imports on purpose, so it's testable anywhere.
"""
import ipaddress
import re
from urllib.parse import urlparse

# A dotted hostname: 2+ labels, each starting/ending with a letter or digit
# (unicode allowed, so internationalised domains like bücher.de work).
_LABEL = r"[^\W_](?:[\w-]*[^\W_])?"
_HOST_RE = re.compile(rf"^{_LABEL}(?:\.{_LABEL})+$")


def normalize_website_url(raw) -> str | None:
    """
    Returns a clean http(s) URL, or None if `raw` isn't a usable website address.

      "example.com"              -> "https://example.com"   (https assumed when no scheme given)
      "http://example.com"       -> unchanged               (never silently upgraded)
      "a.com;http://b.com"       -> "https://a.com"         (OSM separates multiple values with ';')
      "ftp://x.com", "javascript:..", "mailto:a@b.com", spaces, no dot, bad port -> None
      private / loopback / link-local IP addresses -> None   (this tool fetches the
                                                              address; don't let it be
                                                              pointed at your own network)
    """
    if raw is None:
        return None

    text = str(raw).split(";")[0].strip()
    if not text or any(ch.isspace() for ch in text):
        return None

    # NOT urlparse's own scheme detection: it treats "example.com:8080/x" as
    # having the scheme "example.com". Only "://" reliably means "has a scheme".
    if "://" not in text:
        text = "https://" + text.lstrip("/")

    try:
        parsed = urlparse(text)
        parsed.port  # raises ValueError for an out-of-range / non-numeric port
    except ValueError:
        return None

    if parsed.scheme.lower() not in ("http", "https"):
        return None
    if "@" in parsed.netloc:  # userinfo — also what "mailto:a@b.com" turns into
        return None

    host = parsed.hostname
    if not host:
        return None

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None  # not an IP literal — a normal hostname, validated below
    if ip is not None:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return None
        return text

    if not _HOST_RE.match(host):
        return None
    return text
