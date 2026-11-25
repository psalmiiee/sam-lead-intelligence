"""
Tests for the "site does not load" check.

The rule: an address nothing answers is a real defect the owner can verify —
but only two kinds of failure are conclusive enough to say so (the domain does
not resolve, or the server refuses the connection). A timeout is not, because
a slow site looks identical from here, and claiming a healthy site is offline
is the exact false claim this project exists to avoid.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.site_findings import extract_findings  # noqa: E402

passed = 0
failed = 0


def check(condition, label):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}")


def ids_of(findings):
    return [f["id"] for f in findings]


print("=== 1. A dead domain is a finding, and it is the only one ===")
findings, notes = extract_findings(
    {}, has_ssl=False, has_viewport=False, reachability={"state": "dns_missing", "notes": []}
)
check(ids_of(findings) == ["site_offline"], f"one finding, id site_offline (got {ids_of(findings)})")
check(findings[0]["severity"] == "high", "it is high severity")
check(findings[0]["category"] == "error", "it files under the error category")
check("domain does not resolve" in findings[0]["detail"], "the detail says the domain is gone")
check(
    not any("skill" in n.lower() for n in notes),
    "no stray tool notes attached",
)

print("\n=== 2. A refused connection is a finding too ===")
findings, _ = extract_findings({}, reachability={"state": "refused", "notes": []})
check(ids_of(findings) == ["site_offline"], "refused server -> site_offline")
check("no server replies" in findings[0]["detail"], "the detail differs from the dead-domain wording")

print("\n=== 3. A timeout is NOT a finding ===")
findings, notes = extract_findings(
    {}, reachability={"state": "timeout", "notes": ["The site did not answer within 10 seconds."]}
)
check(findings == [], "a slow site is never reported as offline")
check(any("did not answer" in n for n in notes), "the notes say the site did not answer")

print("\n=== 4. A site that answers is measured normally ===")
findings, notes = extract_findings(
    {}, has_ssl=False, reachability={"state": "up", "status": 200, "notes": []}
)
check("site_offline" not in ids_of(findings), "no offline finding for a working site")
check("no_ssl" in ids_of(findings), "the SSL finding still appears")

findings, notes = extract_findings(
    {}, has_ssl=True, has_viewport=False, reachability={"state": "server_error", "status": 500, "notes": []}
)
check("site_offline" not in ids_of(findings), "a 500 is not an offline site")
check("no_viewport" in ids_of(findings), "other checks still run on a 500")

print("\n=== 5. A 403 means the site is up, so it is never offline ===")
findings, _ = extract_findings({}, has_ssl=True, reachability={"state": "up", "status": 403, "notes": []})
check(findings == [], "a site that refuses bots is not reported as dead")

print("\n=== 6. The pitch list and the Site Offline filter both use it ===")
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from db.models import Base, Lead  # noqa: E402
from routers import leads as leads_router  # noqa: E402

engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
db = sessionmaker(bind=engine)()

offline = Lead(
    company_name="Gone Ltd",
    country="US",
    website_url="https://gone.example/",
    has_website=True,
    website_is_own=True,
    assessment_findings=[extract_findings({}, reachability={"state": "dns_missing"})[0][0]],
)
timeout = Lead(
    company_name="Slow Ltd",
    country="US",
    website_url="https://slow.example/",
    has_website=True,
    website_is_own=True,
    assessment_findings=[],
    assessment_tool_notes=["The site did not answer within 10 seconds."],
)
db.add_all([offline, timeout])
db.commit()

by_issue = {lead.id for lead in leads_router.list_leads(issue="site_offline", db=db)}
check(offline.id in by_issue, "the offline lead appears under Site Offline")
check(timeout.id not in by_issue, "the time-out lead does not")

pitched = {lead.id for lead in leads_router.list_leads(issue="pitchable", db=db)}
check(offline.id in pitched, "an offline site is worth pitching")
check(timeout.id not in pitched, "a slow one is not")

print("\n" + "=" * 60)
if failed:
    print(f"RESULT: {passed} passed, {failed} FAILED")
    sys.exit(1)
print(f"RESULT: all {passed} checks passed")
