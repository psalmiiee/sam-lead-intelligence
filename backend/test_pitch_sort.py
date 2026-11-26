"""
Tests for the "Pitch strength (best first)" sort.

The rule: order leads by how undeniable their proven defect is to the owner,
not by lead_score. lead_score is null whenever the site could not be measured,
so a score sort pushes a business with a dead website to the bottom of the
list — the opposite of where the strongest pitch belongs.

Tiers, strongest first:
    0 site offline / domain does not resolve / connection refused
    1 browser security warning (no SSL, mixed content)
    2 unusable on a phone (no viewport)
    3 slow page (measured delay, or performance score under 50)
    4 scripts throwing errors
    5 only lesser findings (contrast, alt text, meta description, links)

The sort must never claim anything: it reads only findings that already exist.
A lead with no findings at all sorts last, and a lead whose checks came back
unknown is never described as having a defect.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from db.database import Base  # noqa: E402
from db.models import Lead  # noqa: E402
from routers.leads import SORT_OPTIONS, _pitch_strength  # noqa: E402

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


def make_lead(**kw):
    findings = kw.pop("findings", None)
    lead = Lead(
        company_name=kw.pop("company_name", "Test"),
        has_website=kw.pop("has_website", True),
        country=kw.pop("country", "US"),
        deleted_at=None,
        **kw,
    )
    if findings is not None:
        # JSON column: assign the list itself, exactly as the app stores it.
        lead.assessment_findings = [
            {"id": f[0], "category": f[1], "severity": f[2], "detail": ""} for f in findings
        ]
    return lead


def ordered_names(leads):
    # A fresh in-memory database per section, so nothing leaks between them.
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add_all(leads)
    session.commit()
    rows = session.query(Lead).order_by(*SORT_OPTIONS["pitch_desc"]()).all()
    tier = _pitch_strength()
    out = []
    for row in rows:
        out.append((row.company_name, session.query(tier).filter(Lead.id == row.id).scalar()))
    session.close()
    return out


print("=== 1. A dead site outranks everything else, even with no lead score ===")
order = ordered_names(
    [
        make_lead(
            company_name="Dead Site",
            lead_score=None,
            performance_score=None,
            findings=[("site_offline", "error", "high")],
        ),
        make_lead(
            company_name="Strong Score",
            lead_score=44,
            performance_score=18,
            findings=[("slow_lcp", "performance", "high")],
        ),
    ]
)
check([n for n, _ in order] == ["Dead Site", "Strong Score"], f"dead site first (got {order})")
check(order[0][1] == 0, f"dead site is tier 0 (got {order[0][1]})")

print("=== 2. Security warning outranks a slow page ===")
order = ordered_names(
    [
        make_lead(
            company_name="No SSL",
            has_ssl=False,
            performance_score=100,
            findings=[("no_ssl", "error", "high")],
        ),
        make_lead(
            company_name="Slow",
            has_ssl=True,
            performance_score=20,
            findings=[("slow_lcp", "performance", "high")],
        ),
    ]
)
check([n for n, _ in order] == ["No SSL", "Slow"], f"SSL first (got {order})")

print("=== 3. A measured slow page outranks one script error ===")
order = ordered_names(
    [
        make_lead(
            company_name="One Script Error",
            performance_score=100,
            findings=[("js_errors", "error", "high")],
        ),
        make_lead(
            company_name="Slow Page",
            performance_score=60,
            findings=[("slow_lcp", "performance", "high")],
        ),
    ]
)
check([n for n, _ in order] == ["Slow Page", "One Script Error"], f"slow first (got {order})")

print("=== 4. Inside the slow tier the worst score leads ===")
order = ordered_names(
    [
        make_lead(company_name="Mild", performance_score=49, findings=[("slow_lcp", "performance", "high")]),
        make_lead(company_name="Awful", performance_score=18, findings=[("slow_lcp", "performance", "high")]),
    ]
)
check([n for n, _ in order] == ["Awful", "Mild"], f"worst score first (got {order})")

print("=== 5. A strong tier wins over a weak symptom on the same lead ===")
order = ordered_names(
    [
        make_lead(
            company_name="Everyone",
            performance_score=95,
            findings=[("no_viewport", "mobile", "high"), ("low_contrast", "accessibility", "medium")],
        ),
        make_lead(
            company_name="Thin",
            performance_score=100,
            findings=[("low_contrast", "accessibility", "medium")],
        ),
    ]
)
check([n for n, _ in order] == ["Everyone", "Thin"], f"visit tier 2 first (got {order})")

print("=== 6. A lead with nothing proven sorts last, and is not given a defect ===")
order = ordered_names(
    [
        make_lead(company_name="Unmeasured", performance_score=None, findings=None),
        make_lead(company_name="Proven", performance_score=100, findings=[("low_contrast", "accessibility", "medium")]),
    ]
)
check([n for n, _ in order] == ["Proven", "Unmeasured"], f"unmeasured last (got {order})")
check(order[1][1] == 5, f"unmeasured is tier 5, not a fabrication (got {order[1][1]})")

print("=== 7. An unknown check is not read as a failed one ===")
# has_ssl / has_viewport False are confirmed failures; None means unknown and
# must never lift a lead into the security or mobile tier on its own.
order = ordered_names(
    [
        make_lead(
            company_name="Unknowns Only",
            has_ssl=None,
            has_viewport=None,
            performance_score=None,
            findings=None,
        ),
        make_lead(
            company_name="Confirmed SSL",
            has_ssl=False,
            performance_score=None,
            findings=[("no_ssl", "error", "high")],
        ),
    ]
)
check(order[0][0] == "Confirmed SSL", f"confirmed failure first (got {order})")
check(order[1][1] == 5, f"unknowns stay in tier 5 (got {order[1][1]})")

print("=== 8. The sort is registered and the old sorts still resolve to columns ===")
check("pitch_desc" in SORT_OPTIONS, "pitch_desc is available")
for key in ("date_desc", "date_asc", "score_desc", "score_asc", "name_asc", "name_desc"):
    check(isinstance(SORT_OPTIONS[key](), tuple) and len(SORT_OPTIONS[key]()) == 1, f"{key} is one clause")
check(len(SORT_OPTIONS["pitch_desc"]()) == 4, "pitch_desc sorts on tier, speed, score, name")

print()
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
