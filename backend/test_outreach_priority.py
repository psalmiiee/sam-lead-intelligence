"""The outreach email must open with the defect the Ledger pitch list names.

Writes nothing and sends nothing — draft_outreach_email is pure.

Real issue strings are used (copied from live lead data), because the whole
point of this check is that the ranking works on the wording the tool
actually stores.
"""
import re

from modules.outreach import (
    _primary_issue_sentence,
    _priority_issue,
    draft_outreach_email,
)

SENDER = dict(
    sender_name="Alex Dev",
    sender_physical_address="1 Test Street, Testville",
    unsubscribe_base_url="https://example.test/unsubscribe",
)

JS = (
    "Scripts on the page throw errors while it loads, which can break buttons, "
    "menus and forms. (8 found)"
)
LCP = "Largest Contentful Paint measured 7.7 s (Google rates 2.5s or less as good)."
CLS = "Cumulative Layout Shift measured 0.556 (Google rates 0.1 or less as good)."
CONTRAST = "This text is hard to read against its background, especially on a phone in daylight."
ENC = "Part or all of the page is served without encryption, so browsers can mark it Not secure."
BROKEN = (
    "Google's test browser got an error response from the page instead of loading it."
)
VIEWPORT = (
    "Phones show a shrunken desktop page, so text is tiny and visitors must pinch and zoom."
)
LINKS = "These links have no text a screen reader can announce. (11 found)"
TOOL_NOTE = "PageSpeed Insights could not be reached from this computer (connection failed)."

print("=== 1. The email opens with the pitched defect, not the stored first issue ===")
check_order = [
    ("speed before accessibility", [JS, CONTRAST, LCP], LCP),
    ("speed before contrast when LCP is listed last", [CONTRAST, JS, CLS], CLS),
    ("a broken page outranks speed", [LCP, BROKEN, CONTRAST], BROKEN),
    ("an unsafe site outranks a broken page", [BROKEN, ENC, LCP], ENC),
    ("phones outrank speed", [CLS, VIEWPORT, LINKS], VIEWPORT),
    (
        "one issue is returned unchanged",
        [LINKS],
        LINKS,
    ),
    (
        "unrelated issues keep their stored order",
        [LINKS, CONTRAST],
        LINKS,
    ),
]

failures = 0


def check(cond, label):
    global failures
    if cond:
        print("  PASS ", label)
    else:
        print("  FAIL ", label)
        failures += 1


for label, issues, expected in check_order:
    check(_priority_issue(issues) == expected, label)

print()
print("=== 2. Tool notes never become the opening line ===")
sentence = _primary_issue_sentence(True, [TOOL_NOTE, LCP], "Acme Ltd")
check(
    sentence == f"I noticed something while looking at Acme Ltd online: {LCP.rstrip('.')}",
    "a tool note is skipped even when it is stored first",
)
check(
    _primary_issue_sentence(True, ["SSL certificate could not be issued."], "Acme Ltd")
    == "I noticed something while looking at Acme Ltd online: SSL certificate could not be issued",
    "a metric or protocol name keeps its capital",
)
check(
    "PageSpeed Insights" not in sentence,
    "no tool diagnostic reaches the prospect",
)
check(
    _primary_issue_sentence(True, [TOOL_NOTE], "Acme Ltd")
    == "I took a look at Acme Ltd's current website",
    "tool notes alone give the neutral opening, not a fake finding",
)

print()
print("=== 3. A raw instance count never opens the sentence ===")
sentence = _primary_issue_sentence(True, [JS, CONTRAST], "Acme Ltd")
check(
    not sentence.split(": ", 1)[-1][0].isdigit(),
    f"the opening word is not a number ({sentence.split(': ', 1)[-1][:24]!r})",
)
check("(8 found)" in sentence, "the count survives, at the end of the issue text")

print()
print("=== 4. The full draft uses the same choice ===")
draft = draft_outreach_email(
    company_name="Acme Ltd",
    contact_first_name="Sam",
    has_website=True,
    assessment_issues=[JS, CONTRAST, LCP],
    **SENDER,
)
check(draft["body"].startswith("Hi Sam,"), "the greeting still leads the email")
check("Largest Contentful Paint" in draft["body"], "the pitched defect is named in the body")
check(
    "Largest Contentful Paint measured" in draft["body"],
    "LCP (speed) opens the email - speed outranks accessibility/contrast",
)
check(
    "throw errors" in draft["body"],
    "the second issue (JS errors) is also included in the body",
)
check("PageSpeed Insights" not in draft["body"], "no tool note in the body")
check(SENDER["sender_physical_address"] in draft["body"], "the compliance footer is still there")

no_site = draft_outreach_email(
    company_name="Acme Ltd",
    contact_first_name=None,
    has_website=False,
    assessment_issues=[LCP],
    **SENDER,
)
check(
    "doesn't currently have a website live" in no_site["body"],
    "a confirmed no-website lead still gets the no-website sentence",
)

try:
    draft_outreach_email(
        company_name="Acme Ltd",
        contact_first_name=None,
        has_website=None,
        assessment_issues=[LCP],
        **SENDER,
    )
    check(False, "an unchecked website is refused")
except ValueError:
    check(True, "an unchecked website is refused rather than asserted about")

print()
print("=== 5. Legacy rows that lead with a count are rewritten, not just skipped ===")
LEGACY = (
    "1 instance found. Part or all of the page is served without encryption, "
    "so browsers can mark it Not secure."
)
sentence = _primary_issue_sentence(True, [LEGACY, CONTRAST], "Acme Ltd")
said = sentence.split(": ", 1)[-1]
check(not re.match(r"^\d", said), f"the legacy count no longer opens the email ({said[:26]!r})")
check("(1 found)" in sentence, "the count survives at the end instead of being dropped")
check("without encryption" in sentence, "the issue itself is still named")
check(
    _priority_issue([LEGACY]) == LEGACY,
    "a legacy encrypted-page row is still recognised as the encrypted-page issue",
)
check(
    _primary_issue_sentence(True, [JS, LEGACY], "Acme Ltd").count("(") == 1,
    "only one count appears once the legacy prefix is rewritten",
)

print()
print("=== 6. A reply-to opt-out replaces the unsubscribe link when there is no domain ===")
NO_URL = dict(SENDER)
NO_URL["unsubscribe_base_url"] = None
draft = draft_outreach_email(
    company_name="Acme Ltd",
    contact_first_name=None,
    has_website=True,
    assessment_issues=[LCP],
    **NO_URL,
)
body = draft["body"]
check(
    "Reply with \"stop\"" in body,
    "a sender with no unsubscribe page still offers a working opt-out",
)
check(
    "example.com" not in body and "unsubscribe" not in body.lower(),
    "no placeholder or broken opt-out link is printed",
)
check(
    "1 Test Street, Testville" in body and "Alex Dev" in body,
    "the postal address and name CAN-SPAM asks for are still there",
)
check(
    draft_outreach_email(
        company_name="Acme Ltd",
        contact_first_name=None,
        has_website=True,
        assessment_issues=[LCP],
        **SENDER,
    )["body"].count("Opt out here: https://example.test/unsubscribe") == 1,
    "a configured unsubscribe URL is still used when one is set",
)

print()
print("RESULT:", "all passed" if failures == 0 else "%d FAILED" % failures)
raise SystemExit(1 if failures else 0)
