import re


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


# The email must open with the same defect the Ledger's pitch list names, not
# whichever issue happened to be stored first. Order matches that list: a site
# browsers call unsafe, then a broken one, then one that is wrong on phones,
# then one that is slow. Anything else keeps its stored order.
# Rows assessed before the count was moved to the end of the sentence still
# carry an "11 instances found. " prefix. Rewrite it on the way into an email,
# so the opening line never starts with a number and the count is not lost.
_LEGACY_COUNT_PREFIX = re.compile(r"^(\d+)\s+instances?\s+found\.\s*", re.I)


def _naturalise(issue: str) -> str:
 match = _LEGACY_COUNT_PREFIX.match(issue)
 if not match:
  return issue
 rest = _LEGACY_COUNT_PREFIX.sub("", issue).rstrip()
 if rest.endswith("."):
  rest = rest[:-1]
 return f"{rest} ({match.group(1)} found)."


_ISSUE_PRIORITY = (
 re.compile(r"without encryption|no valid ssl|certificate", re.I),
 re.compile(r"error response from the page", re.I),
 re.compile(r"shrunken desktop page|no mobile viewport", re.I),
 re.compile(r"largest contentful paint|layout shift|total blocking time", re.I),
)


# Wording that opens with a proper name — a metric or a protocol — keeps its
# capital. "largest Contentful Paint" reads like a typo, not a measurement.
_KEEP_CAPITAL = (
 "Largest Contentful Paint",
 "Cumulative Layout Shift",
 "Total Blocking Time",
 "SSL",
 "HTTPS",
 "Google",
)


def _priority_index(issue: str) -> int:
 for rank, pattern in enumerate(_ISSUE_PRIORITY):
  if pattern.search(issue):
   return rank
 return len(_ISSUE_PRIORITY)


def _priority_issue(findings: list[str]) -> str:
 """The problem to open the email with: the most severe, earliest wins ties."""
 best = findings[0]
 best_rank = _priority_index(best)
 for issue in findings[1:]:
  rank = _priority_index(issue)
  if rank < best_rank:
   best, best_rank = issue, rank
 return best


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
    findings = [
   _naturalise(i) for i in assessment_issues if not i.startswith(TOOL_NOTE_PREFIXES)
  ]
    if not findings:
        return f"I took a look at {company_name}'s current website"

    issue = _priority_issue(findings).rstrip(".")
    if issue and not issue.startswith(_KEEP_CAPITAL):
        issue = issue[0].lower() + issue[1:]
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

    # CAN-SPAM needs a real sender name, a real postal address, and a working
    # opt-out. A reply-to-opt-out is a working opt-out, so an unsubscribe URL
    # is no longer required — a business with no domain must still be able to
    # send email that is both honest and compliant.
    if not (sender_name and sender_physical_address):
        raise OutreachComplianceNotConfigured(
            "Sender Name and Physical Mailing Address must both be set on the "
            "Config screen before outreach drafts can be generated — these are "
            "required for CAN-SPAM / GDPR-compliant email."
        )

    greeting = f"Hi {contact_first_name}," if contact_first_name else f"Hi there,"
    issue_sentence = _primary_issue_sentence(has_website, assessment_issues, company_name)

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

{issue_sentence}.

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
