"""
Tests for modules/own_site.py and for the pitch list honouring it.

The rule under test: a defect measured on a directory, a marketplace or a
chain's own site is a real measurement but not this business's problem, so it
must never be pitched as one. "Cannot tell" is not "not theirs" and must stay
in the list.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.own_site import classify, own_site_verdict  # noqa: E402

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


print("=== 1. A directory or marketplace address is never 'their site' ===")
cases = [
    ("Second Hand Bookshop", "https://www.homesandantiques.com/interiors/shops/x", False),
    ("Blasingame Law", "https://www.visitathensga.com/listing/blasingame", False),
    ("UGA Bursar", "https://www.waze.com/live-map/directions/us/ga/athens", False),
    ("Insomnia Cookies", "https://postmates.com/store/insomnia-cookies", False),
    ("Wells and McElwee PC", "https://www.lawyers.com/athens/georgia/wells", False),
    ("East Athens Family Dentistry", "https://dentistdig.com/ga/athens/16294", False),
    ("Daniels & Rothman, P.C.", "https://google.com", False),
]
for name, url, expected in cases:
    verdict = own_site_verdict(name, url)
    check(verdict["is_own"] is expected, f"{name} -> {verdict['is_own']} ({verdict['reason'][:50]})")

print("\n=== 2. A chain's own site is refused: head office cannot buy a fix ===")
for name, url in [
    ("Waffle House", "https://locations.wafflehouse.com/athens-ga-20"),
    ("Holland & Barrett", "https://www.hollandandbarrett.com/stores/sheringham"),
    ("Pep Boys", "https://www.pepboys.com/stores/ga/atlanta/16"),
]:
    verdict = own_site_verdict(name, url)
    check(verdict["is_own"] is False, f"{name} is judged head office's site")

print("\n=== 3. The business's own domain is recognised from its name ===")
for name, url in [
    ("Crowe Law Firm", "https://www.lawofficeofdavidcrowe.com/"),
    ("Athens Bagel Company", "https://www.athensbagel.com/"),
    ("Sheringham Nail Bar", "https://sheringhamnails.co.uk/"),
    ("McRae Dental", "https://www.mcraedental.com/our-services/"),
]:
    verdict = own_site_verdict(name, url)
    check(verdict["is_own"] is True, f"{name} is recognised as their own site")

print("\n=== 4. Unknown stays unknown, never 'not theirs' ===")
for name, url in [
    ("ADD Drug", "https://add-drugstore.com/"),
    ("Some Business Ltd", "https://unrelated-word.com/"),
]:
    verdict = own_site_verdict(name, url)
    check(verdict["is_own"] is None, f"{name} is 'cannot tell', not a refusal")

check(own_site_verdict("Anything", "")["is_own"] is None, "a lead with no address is 'cannot tell'")
check(own_site_verdict("Anything", None)["is_own"] is None, "a NULL address is 'cannot tell'")

print("\n=== 5. The pitch list refuses 'not theirs' and keeps 'cannot tell' ===")
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from db.models import Base, Lead  # noqa: E402
from routers import leads as leads_router  # noqa: E402

engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
db = sessionmaker(bind=engine)()


def add(name, **kwargs):
    lead = Lead(company_name=name, country="US", **kwargs)
    db.add(lead)
    db.flush()
    return lead


own_slow = add("Own Slow Ltd", website_url="https://ownslow.com", has_website=True,
               performance_score=20, website_is_own=True)
elsewhere = add("Elsewhere Ltd", website_url="https://yelp.com/biz/x", has_website=True,
                performance_score=18, website_is_own=False)
unclear = add("Unclear Ltd", website_url="https://add-drugstore.com", has_website=True,
              performance_score=22, website_is_own=None)
db.commit()

pitched = {lead.id for lead in leads_router.list_leads(issue="pitchable", db=db)}
check(own_slow.id in pitched, "a slow site the business owns is pitched")
check(unclear.id in pitched, "'cannot tell' is still offered, not hidden")
check(elsewhere.id not in pitched, "a slow page on yelp.com is NOT pitched at them")

print("\n" + "=" * 60)
if failed:
    print(f"RESULT: {passed} passed, {failed} FAILED")
    sys.exit(1)
print(f"RESULT: all {passed} checks passed")
