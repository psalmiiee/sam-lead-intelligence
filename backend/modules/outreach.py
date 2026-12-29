"""
Drafts a personalized outreach email from real assessment findings. Draft
only — this module never sends anything. Every draft includes a compliance
footer (CAN-SPAM: physical address + unsubscribe; GDPR-friendly one-click
opt-out for NL leads) built from the caller-provided sender identity, not
hardcoded, so the footer is never accidentally shipped without real
business details filled in.
"""


import re

class OutreachComplianceNotConfigured(Exception):
    pass


# Issue-list entries that are notes FROM THE TOOL to the user, not
# observations about the prospect's website. They must never become the
# opening line of an email to the prospect.
TOOL_NOTE_PREFIXES = ("PageSpeed Insights", "Website not yet checked")


def _issue_priority_rank(issue: str) -> int:
    low = issue.lower()
    if "without encryption" in low or "not secure" in low:
        return 0
    if "error response" in low:
        return 1
    if "shrunken desktop" in low or "pinch and zoom" in low:
        return 2
    if "largest contentful paint" in low or "cumulative layout shift" in low:
        return 3
    return 4


def _priority_issue(issues: list[str]) -> str:
    if not issues:
        return ""
    best_idx = 0
    best_rank = _issue_priority_rank(issues[0])
    for i, iss in enumerate(issues[1:], start=1):
        r = _issue_priority_rank(iss)
        if r < best_rank:
            best_rank = r
            best_idx = i
    return issues[best_idx]


def _rewrite_legacy_count(issue: str) -> str:
    m = re.match(r"^(\d+)\s+instance(?:s)?\s+found\.\s*(.*)$", issue, re.IGNORECASE)
    if not m:
        return issue
    count, rest = m.group(1), m.group(2).strip()
    if not rest:
        return issue
    if "(" in rest:
        return rest
    return f"{rest} ({count} found)"


def _primary_issue_sentence(has_website: bool, assessment_issues: list[str] | None, company_name: str) -> str:
    if not has_website:
        return f"I noticed {company_name} doesn't currently have a website live"
    if not assessment_issues:
        return f"I took a look at {company_name}'s current website"

    # Use the first concrete issue rather than dumping the whole list —
    # a cold email naming one specific, credible problem reads as researched;
    # a bullet list of five reads as a mail-merge.
    #
    # Only the first character is lowercased (not the whole string) so that
    # acronyms inside the finding — SSL, TTFB, LCP — don't get mangled into
    # "ssl"/"ttfb", which reads like a typo in a cold email.
    findings = [i for i in assessment_issues if not i.startswith(TOOL_NOTE_PREFIXES)]
    if not findings:
        return f"I took a look at {company_name}'s current website"

    picked = _rewrite_legacy_count(_priority_issue(findings))
    issue = picked.rstrip(".")
    return f"I noticed something while looking at {company_name} online: {issue}"


def draft_outreach_email(
    company_name: str,
    contact_first_name: str | None,
    has_website: bool,
    assessment_issues: list[str] | None,
    sender_name: str | None,
    sender_physical_address: str | None,
    unsubscribe_base_url: str | None,
    sender_service_description: str = "web design and development",
) -> dict:
    if has_website is None:
        # Unknown is not the same as "has no website". Refuse rather than
        # let the email assert something nobody has checked.
        raise ValueError("Cannot draft outreach: this lead's website status hasn't been checked yet.")

    if not (sender_name and sender_physical_address):
        raise OutreachComplianceNotConfigured(
            "Sender Name and Physical Mailing Address must both be set on the "
            "Config screen before outreach drafts can be generated — these are "
            "required for CAN-SPAM / GDPR-compliant email."
        )

    greeting = f"Hi {contact_first_name}," if contact_first_name else f"Hi there,"
    issue_sentence = _primary_issue_sentence(has_website, assessment_issues, company_name)
    _findings = [i for i in (assessment_issues or []) if not i.startswith(TOOL_NOTE_PREFIXES)] if has_website else []
    _primary = _priority_issue(_findings) if _findings else ""
    _others = [i for i in _findings if i != _primary]
    _extra = (" I also noticed " + "; ".join(o.rstrip(".") for o in _others) + ".") if _others else ""

    subject = (
        f"Quick note about {company_name}'s website"
        if has_website
        else f"{company_name} — thought you might want a website"
    )

    if unsubscribe_base_url:
        opt_out_line = f"Don't want emails like this? Opt out here: {unsubscribe_base_url}"
    else:
        opt_out_line = (
            'Don\'t want emails like this? Reply with "stop" and I won\'t contact '
            "you again."
        )

    body = f"""{greeting}

{issue_sentence}.{_extra}

I'm {sender_name}, and I do {sender_service_description} for various businesses and business organizations. If it's useful, I'd be glad to send over a couple of specific suggestions — no obligation either way.

Would you be open to a short reply, either way?

Best,
{sender_name}

---
{sender_name}
{sender_physical_address}
{opt_out_line}
"""

    return {"subject": subject, "body": body}
