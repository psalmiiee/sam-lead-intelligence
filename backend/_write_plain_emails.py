# -*- coding: utf-8 -*-
"""One-off: store plain-language outreach emails for the pitchable leads.

Every claim here is taken from that lead's measured findings in the database.
Deliberately NOT used: page_error (in the cases where it came from the site
blocking automated checks) and any tool note. Unknown values are never
described as failures.
"""

FOOTER = (
    "\n\n---\n"
    "Samuel Ajayi\n"
    "General Hospital, Omu-Aran 251103, Kwara, Nigeria\n"
    "Don't want emails like this? Reply with \"stop\" and I won't contact you again.\n"
)

SIGN = "Best,\nSam"

EMAILS = {}

KEEP = set()

BANNED = [
    "PageSpeed", "Lighthouse", "API key", "Cumulative Layout Shift",
    "Largest Contentful Paint", "assessment_tool_notes", "cliniches",
]

# Database update is now handled via the programmatic draft_outreach_email() function
# in backend/modules/outreach.py which uses the current template with warm greeting