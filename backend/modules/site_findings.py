"""
Turns a Lighthouse `audits` dict into real, checkable findings — the things a
visitor actually experiences as broken, slow, or inaccessible.

Design rules, all of them learned from defects this module replaces:

1. **Every finding comes from an audit Google actually returned.** Nothing is
   inferred from the site's country, its name, or how it looks.

2. **A missing audit is not a pass and not a failure.** Lighthouse drops and
   renames audits between versions (the `viewport`, `tap-targets` and
   `font-size` audits are gone from the current PageSpeed), so a missing audit
   produces a *tool note* saying it could not be measured, never a finding.
   This is the project's standing rule: "couldn't check" must look different
   from "no".

3. **Findings carry a stable `id`, never matched on English text.** The old
   code decided which fixes to show by regexing the finding strings
   (`/viewport/i`), which breaks the moment the wording changes.

4. **Item counts come from Google's own `details.items`**, so "11 links have no
   readable text" is a number Lighthouse counted, not one we made up.

Pure logic: no network, no database, no framework imports. Testable anywhere.
"""

# ---------------------------------------------------------------------------
# Core Web Vitals thresholds — Google's own published boundaries, not ours.
# https://web.dev/vitals/ : "good" / "needs improvement" / "poor".
# We report the measured value and the verdict; we never invent a score.
# ---------------------------------------------------------------------------
CWV_THRESHOLDS = {
    # audit key: (good_max, poor_min, unit, human name, direction)
    "largest-contentful-paint": (2.5, 4.0, "s", "Largest Contentful Paint", "lower"),
    "cumulative-layout-shift": (0.1, 0.25, "", "Cumulative Layout Shift", "lower"),
    "total-blocking-time": (2000, 6000, "ms", "Total Blocking Time", "lower"),
}

# Audits whose score==0 means a concrete defect. (id, audit key, label, detail
# template, severity, category) — the detail is what the prospect is told.
# Only audits that the current PageSpeed actually still returns are listed;
# a missing one becomes a tool note automatically (see MISSING_AUDIT_NOTES).
BINARY_FINDINGS = [
    (
        "page_error",
        "http-status-code",
        "The page returns an error status",
        "Google's test browser got an error response from the page instead of loading it.",
        "high",
        "error",
    ),
    (
        "js_errors",
        "errors-in-console",
        "JavaScript errors in the browser",
        "Scripts on the page throw errors while it loads, which can break buttons, menus and forms.",
        "high",
        "error",
    ),
    (
        "mixed_content",
        "mixed-content",
        "Mixed content on a secure page",
        "Some page elements load over unencrypted HTTP, which can trigger browser security warnings.",
        "high",
        "error",
    ),
    (
        "broken_links",
        "link-check",
        "Broken links on the page",
        "Some internal links point to missing pages, which visitors or search engines cannot access.",
        "medium",
        "seo",
    ),
    (
        "no_title",
        "document-title",
        "Pages have no title",
        "The browser tab and Google search results show no page title, which costs visibility in search.",
        "medium",
        "seo",
    ),
    (
        "no_meta_description",
        "meta-description",
        "No meta description",
        "Google has no summary to show under the link in search results, so it invents one.",
        "medium",
        "seo",
    ),
    (
        "no_lang",
        "html-has-lang",
        "Page language not declared",
        "Screen readers cannot tell which language to read the page in.",
        "medium",
        "accessibility",
    ),
    (
        "missing_alt",
        "image-alt",
        "Images missing alternative text",
        "Screen-reader users hear nothing for these images, and they are invisible to search engines.",
        "medium",
        "accessibility",
    ),
    (
        "low_contrast",
        "color-contrast",
        "Text with too little contrast",
        "This text is hard to read against its background, especially on a phone in daylight.",
        "medium",
        "accessibility",
    ),
    (
        "unlabelled_links",
        "link-name",
        "Links with no readable text",
        "These links have no text a screen reader can announce, so they are unusable for blind visitors.",
        "medium",
        "accessibility",
    ),
    (
        "vague_link_text",
        "link-text",
        "Vague link text",
        "Links named 'click here' or 'read more' tell visitors and Google nothing about where they lead.",
        "low",
        "seo",
    ),
    (
        "uncrawlable_links",
        "crawlable-anchors",
        "Links Google cannot follow",
        "These links are built so search engines cannot crawl them.",
        "low",
        "seo",
    ),
    (
        "oversized_images",
        "image-size",
        "Images larger than displayed",
        "Images are served larger than needed, slowing page load and wasting bandwidth.",
        "low",
        "performance",
    ),
    (
        "unused_images",
        "unused-images",
        "Images not used in CSS",
        "CSS files contain images that are never loaded, adding unnecessary weight to the page.",
        "low",
        "performance",
    ),
    (
        "non_modern_images",
        "modern-image-formats",
        "Images use outdated format",
        "Images are in JPEG or PNG format instead of modern WebP or AVIF for better compression.",
        "low",
        "performance",
    ),
]

# Audits this module knows about but which the CURRENT PageSpeed does not
# return. When absent, that is recorded as a tool note so the user knows the
# check simply did not happen — rather than silently assuming the site passed.
#
# Deliberately empty. It used to carry "tap-targets" and "font-size", which
# Lighthouse has removed from its report entirely. Those two audits are gone
# for EVERY site, so the note said nothing about a particular business while
# still making assessment_tool_notes non-empty on every assessed lead — which
# made the "Partly Unchecked" filter match the whole assessed ledger and never
# empty, no matter how many refreshes ran. A note belongs here only when its
# absence is a fact about this run (an audit that is sometimes returned and
# sometimes not), never when the audit no longer exists at all.
MISSING_AUDIT_NOTES = {}

_VITAL_IDS = {
    "largest-contentful-paint": "slow_lcp",
    "cumulative-layout-shift": "layout_shift",
    "total-blocking-time": "blocking_time",
}


def _score_of(audit):
    """Lighthouse scores are 0..1 floats, or None. Anything else is not a score."""
    if not isinstance(audit, dict):
        return None
    score = audit.get("score")
    if isinstance(score, bool):
        return None
    if isinstance(score, (int, float)) and 0 <= score <= 1:
        return float(score)
    return None


def _item_count(audit):
    """
    How many concrete items Lighthouse listed for this audit, or None.

    None is deliberate and different from 0: some audits have no item list at
    all, and reporting "0 items" for those would imply we counted and found
    none.
    """
    if not isinstance(audit, dict):
        return None
    details = audit.get("details")
    if not isinstance(details, dict):
        return None
    items = details.get("items")
    if not isinstance(items, list):
        return None
    return len(items)


def _numeric_value(audit):
    """The raw measured number from an audit (`numericValue`), or None."""
    if not isinstance(audit, dict):
        return None
    value = audit.get("numericValue")
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _vital_finding(audit_key, audit):
    """
    A Core Web Vitals audit carries a real measured value. We report the value
    and Google's own verdict for it, and only emit a finding when Google's
    verdict is not "good".
    """
    good_max, poor_min, unit, name, _ = CWV_THRESHOLDS[audit_key]
    raw = _numeric_value(audit)
    if raw is None:
        return None

    # CLS is a unitless ratio and comes through as its own value; LCP/TBT are
    # milliseconds in numericValue, so convert to the unit Google displays.
    if audit_key == "cumulative-layout-shift":
        value = raw
        shown = f"{raw:.3f}"
    else:
        seconds = raw / 1000.0
        value = seconds
        shown = f"{seconds:.1f} s"

    if value <= good_max:
        return None  # Google says this is good; nothing to report
    verdict = "poor" if value > poor_min else "needs improvement"
    return {
        "id": _VITAL_IDS[audit_key],
        "label": f"{name} {verdict}",
        "detail": f"{name} measured {shown} (Google rates {good_max}{unit or ''} or less as good).",
        "severity": "high" if verdict == "poor" else "medium",
        "category": "performance",
        "count": None,
    }


def make_ssl_finding():
    """
    The single SSL finding, in one place.

    Used both by extract_findings() and by recheck_ssl_findings.py, so a
    corrected lead gets exactly the same finding shape as a freshly assessed
    one. Duplicating this dict in two files is how the two drift apart.
    """
    return {
        "id": "no_ssl",
        "label": "No valid SSL certificate",
        "detail": "The certificate is expired, issued for a different name, or not trusted, so browsers warn visitors.",
        "severity": "high",
        "category": "error",
        "count": None,
    }


def make_site_offline_finding(state="refused"):
    """
    The one finding this project can make without any measurement at all: the
    address was opened and nothing answered.

    Only two states are conclusive enough to claim:

      dns_missing - the domain does not resolve anywhere. The site is gone.
      refused     - the host exists but nothing is listening, i.e. the server
                    is down or the hosting has lapsed.

    A timeout is deliberately NOT here: a site that is merely slow would look
    the same, and telling an owner their site is offline when it loaded for
    them is exactly the kind of false claim this project refuses to make.
    """
    if state == "dns_missing":
        detail = (
            "The saved address no longer exists: the domain does not resolve, so the site "
            "cannot open in any browser."
        )
    else:
        detail = (
            "The address answers the domain name but no server replies, so visitors get an "
            "error page instead of the site."
        )
    return {
        "id": "site_offline",
        "label": "The website does not load",
        "detail": detail,
        "severity": "high",
        "category": "error",
        "count": None,
    }


OFFLINE_STATES = ("dns_missing", "refused")


def extract_findings(audits, has_ssl=None, has_viewport=None, viewport_note=None, reachability=None):
    """
    Builds (findings, tool_notes) from Lighthouse audits plus the two checks
    this project runs itself.

    findings   - list of dicts: {id, label, detail, severity, category, count}
                 Only real, observed defects. Safe to show a prospect.
    tool_notes - list of strings: which checks did NOT happen and why.
                 Never shown to a prospect as a problem.

    `has_ssl`      : True / False / None from _check_ssl
    `has_viewport` : True / False / None from _check_viewport_meta (raw HTML —
                     this still works even though Lighthouse dropped its own
                     viewport audit)
    `viewport_note`: _check_viewport_meta's own reason when it could not read
                     the page (HTTP 403, dead address, timeout...). Preferred
                     over the generic wording, so the note says what happened.
    """
    findings = []
    tool_notes = []
    audits = audits if isinstance(audits, dict) else {}

    # An address nobody answers outranks everything else, and it also explains
    # the other checks: the TLS and viewport results are artifacts of "nothing
    # replied", not facts about the site, so they are not reported on their own.
    offline = isinstance(reachability, dict) and reachability.get("state") in OFFLINE_STATES
    if offline:
        findings.append(make_site_offline_finding(reachability["state"]))
        tool_notes.extend(reachability.get("notes") or [])
        return findings, tool_notes
    if isinstance(reachability, dict) and reachability.get("state") == "timeout":
        # Could be a dead site or just a very slow one. Not a finding.
        tool_notes.append(
            reachability.get("notes", [""])[0]
            if reachability.get("notes")
            else "The site did not answer, so it could not be checked."
        )

    # --- Checks this project performs directly ----------------------------
    if has_ssl is False:
        findings.append(make_ssl_finding())
    elif has_ssl is None:
        tool_notes.append(
            "SSL certificate could not be verified from this computer — this is not a finding about the site."
        )

    if has_viewport is False:
        findings.append(
            {
                "id": "no_viewport",
                "label": "No mobile viewport tag",
                "detail": "Phones show a shrunken desktop page, so text is tiny and visitors must pinch and zoom.",
                "severity": "high",
                "category": "mobile",
                "count": None,
            }
        )
    elif has_viewport is None:
        tool_notes.append(
            viewport_note
            or "Mobile viewport tag could not be read (the page did not return HTML we could check)."
        )

    # --- Lighthouse binary audits ----------------------------------------
    for finding_id, audit_key, label, detail, severity, category in BINARY_FINDINGS:
        audit = audits.get(audit_key)
        if audit is None:
            # Not returned at all: we simply do not know. Never a finding.
            continue
        if _score_of(audit) != 0:
            continue
        count = _item_count(audit)
        # "11 links" is far more credible than "some links", and it is a number
        # Google counted. Only added when Lighthouse actually supplied items.
        # The count goes at the END: this wording reaches the prospect in the
        # audit report and in the outreach email, and "11 instances found. …"
        # at the start of a sentence reads like a scraper, not a person.
        shown_detail = detail
        if count:
            shown_detail = f"{detail} ({count} found)"
        findings.append(
            {
                "id": finding_id,
                "label": label,
                "detail": shown_detail,
                "severity": severity,
                "category": category,
                "count": count,
            }
        )

    # --- Core Web Vitals --------------------------------------------------
    for audit_key in CWV_THRESHOLDS:
        audit = audits.get(audit_key)
        if audit is None:
            continue
        finding = _vital_finding(audit_key, audit)
        if finding:
            findings.append(finding)

    # --- Audits we wanted but Google did not return -----------------------
    for audit_key, note in MISSING_AUDIT_NOTES.items():
        if audit_key not in audits:
            tool_notes.append(note)

    # Order: most severe first, then by category, so the first finding (the one
    # outreach quotes) is the most compelling truthful thing we can say.
    severity_rank = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (severity_rank.get(f["severity"], 3), f["id"]))

    return findings, tool_notes


def merge_findings(main_findings, additional_findings):
    """
    Merge additional findings into the main findings list.

    This allows for extending findings after the main extraction,
    useful for adding derived insights from category scores.
    """
    all_findings = list(main_findings)
    for finding in additional_findings:
        # Check if we already have this finding
        if not any(f.get("id") == finding.get("id") for f in all_findings):
            all_findings.append(finding)

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    all_findings.sort(key=lambda f: (severity_rank.get(f["severity"], 3), f["id"]))
    return all_findings


def findings_to_issue_strings(findings):
    """
    The human-readable list kept in Lead.assessment_issues.

    Kept as plain strings because outreach.py and the printable report consume
    strings; deriving them here keeps one source of truth. Each string is
    a real finding — tool notes never appear here.
    """
    return [f["detail"] for f in findings] if findings else []


# ---------------------------------------------------------------------------
# Category scores
# ---------------------------------------------------------------------------
LIGHTHOUSE_CATEGORIES = ("performance", "accessibility", "best-practices", "seo")


def extract_category_scores(lighthouse):
    """
    Pulls Google's four category scores (0-100 ints) out of a lighthouseResult.

    These are Lighthouse's own carefully calculated scores. The old code
    requested only `performance` and threw the rest away, then substituted
    hand-picked weights. Returns {category: int or None}.
    """
    scores = {name: None for name in LIGHTHOUSE_CATEGORIES}
    if not isinstance(lighthouse, dict):
        return scores
    categories = lighthouse.get("categories")
    if not isinstance(categories, dict):
        return scores

    for name in LIGHTHOUSE_CATEGORIES:
        entry = categories.get(name)
        if not isinstance(entry, dict):
            continue
        score = entry.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            continue
        if 0 <= score <= 1:
            scores[name] = round(score * 100)
    return scores


# ---------------------------------------------------------------------------
# Additional findings from Lighthouse categories not in BINARY_FINDINGS
# These are derived from Lighthouse data but need special handling
# ---------------------------------------------------------------------------

def extract_additional_findings(audits, category_scores):
    """
    Extract findings from category scores and other Lighthouse data.

    Returns a list of findings based on:
    - Category scores (accessibility, best-practices, SEO)
    - Mixed content detection
    - Image optimization opportunities

    These are additional insights beyond the binary findings.
    """
    findings = []

    if not isinstance(audits, dict):
        return findings

    # Mixed content check
    mixed_content_audit = audits.get("mixed-content")
    if isinstance(mixed_content_audit, dict) and _score_of(mixed_content_audit) == 0:
        count = _item_count(mixed_content_audit)
        details = []
        if count:
            details.append(f"{count} insecure resources detected")
        # Get specific details if available
        items = mixed_content_audit.get("details", {}).get("items", [])
        if isinstance(items, list) and len(items) > 0:
            # Show up to 3 specific URLs
            for item in items[:3]:
                if isinstance(item, dict):
                    url = item.get("url", "")
                    if url:
                        details.append(str(url))

        detail = "Mixed content detected on a secure page."
        if details:
            detail = f"{detail} ({', '.join(details)}"
        findings.append({
            "id": "mixed_content",
            "label": "Mixed content on a secure page",
            "detail": detail,
            "severity": "high",
            "category": "security",
            "count": _item_count(mixed_content_audit),
        })

    # Image size issues
    image_audit = audits.get("image-size")
    if isinstance(image_audit, dict) and _score_of(image_audit) == 0:
        count = _item_count(image_audit)
        if count:
            findings.append({
                "id": "oversized_images",
                "label": "Images larger than displayed",
                "detail": f"Images are served at larger dimensions than needed ({count} found).",
                "severity": "low",
                "category": "performance",
                "count": count,
            })

    # Unused images in CSS
    unused_audit = audits.get("unused-images")
    if isinstance(unused_audit, dict) and _score_of(unused_audit) == 0:
        count = _item_count(unused_audit)
        if count:
            findings.append({
                "id": "unused_images",
                "label": "Unused images in CSS",
                "detail": f"CSS contains images that are not used ({count} found).",
                "severity": "low",
                "category": "performance",
                "count": count,
            })

    # Character encoding
    charset_audit = audits.get("character-encoding")
    if isinstance(charset_audit, dict) and _score_of(charset_audit) == 0:
        findings.append({
            "id": "missing_charset",
            "label": "Character encoding not declared",
            "detail": "Page character encoding is not declared, which can cause display problems.",
            "severity": "low",
            "category": "seo",
            "count": None,
        })

    # Link check for broken internal links
    link_check = audits.get("link-check")
    if isinstance(link_check, dict) and _score_of(link_check) == 0:
        count = _item_count(link_check)
        if count:
            findings.append({
                "id": "broken_links",
                "label": "Broken internal links",
                "detail": f"Some internal links point to missing pages ({count} found).",
                "severity": "medium",
                "category": "seo",
                "count": count,
            })

    # Best practices findings from category score
    best_practices = category_scores.get("best-practices")
    if best_practices is not None and best_practices < 80:
        # Get specific issues from best-practices audit
        bp_audit = audits.get("best-practices")
        if isinstance(bp_audit, dict):
            items = bp_audit.get("details", {}).get("items", [])
            if isinstance(items, list) and len(items) > 0:
                # Report the most critical best-practices issue
                for item in items:
                    if isinstance(item, dict):
                        item_id = item.get("id", "")
                        if item_id == "modern-image-formats":
                            count = _item_count(bp_audit)
                            findings.append({
                                "id": "non_modern_images",
                                "label": "Images use deprecated format",
                                "detail": "Some images use formats that could be modernized to WebP or AVIF for better compression.",
                                "severity": "medium",
                                "category": "performance",
                                "count": None,
                            })
                            break

    return findings
