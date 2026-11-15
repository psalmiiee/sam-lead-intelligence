"""
Drafts a personalized outreach email from real assessment findings. Draft
only — this module never sends anything. Every draft includes a compliance
footer (CAN-SPAM: physical address + unsubscribe; GDPR-friendly one-click
opt-out for NL leads) built from the caller-provided sender identity, not
hardcoded, so the footer is never accidentally shipped without real
business details filled in.
"""


class OutreachComplianceNotConfigured(Exception):
    pass


# Issue-list entries that are notes FROM THE TOOL to the user, not
# observations about the prospect's website. They must never become the
# opening line of an email to the prospect.
TOOL_NOTE_PREFIXES = ("PageSpeed Insights", "Website not yet checked")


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

    issue = findings[0].rstrip(".")
    issue = (issue[0].lower() + issue[1:]) if issue else issue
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

    if not (sender_name and sender_physical_address and unsubscribe_base_url):
        raise OutreachComplianceNotConfigured(
            "Sender Name, Physical Mailing Address, and Unsubscribe URL must all be set "
            "on the Config screen before outreach drafts can be generated — these are "
            "required for CAN-SPAM / GDPR-compliant email."
        )

    greeting = f"Hi {contact_first_name}," if contact_first_name else f"Hi there,"
    issue_sentence = _primary_issue_sentence(has_website, assessment_issues, company_name)

    subject = (
        f"Quick note about {company_name}'s website"
        if has_website
        else f"{company_name} — thought you might want a website"
    )

    body = f"""{greeting}

{issue_sentence}.

I'm {sender_name}, and I do {sender_service_description} for small and mid-sized businesses. If it's useful, I'd be glad to send over a couple of specific suggestions — no obligation either way.

Would you be open to a short reply, either way?

Best,
{sender_name}

---
{sender_name}
{sender_physical_address}
Don't want emails like this? Opt out here: {unsubscribe_base_url}
"""

    return {"subject": subject, "body": body}
