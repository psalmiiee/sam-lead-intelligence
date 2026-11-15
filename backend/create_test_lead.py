"""
One-time manual test script. Inserts a single fake lead directly into the
database using the SAME models and scoring logic the real app uses — this
tests the data model and the lead-detail page rendering, not a shortcut
around either.

Run this once from the backend/ folder (with venv active):
    python create_test_lead.py

Then open http://127.0.0.1:8000 in your browser — the fake lead will show
up in the ledger table. Click it to open the detail page.

Safe to run multiple times; each run adds one more test row.
"""
from datetime import datetime

from db.database import SessionLocal, init_db
from db.models import DecisionMaker, Lead, LeadStatus
from modules import scoring
from modules.enrichment import linkedin_search_url

init_db()  # make sure tables exist even if the server hasn't been started yet

db = SessionLocal()

assessment_issues = [
    "The certificate is expired, issued for a different name, or not trusted, so browsers warn visitors.",
    "Phones show a shrunken desktop page, so text is tiny and visitors must pinch and zoom.",
    "Largest Contentful Paint measured 4.8 s (Google rates 2.5s or less as good).",
]

assessment_findings = [
    {
        "id": "no_ssl",
        "label": "No valid SSL certificate",
        "detail": assessment_issues[0],
        "severity": "high",
        "category": "error",
        "count": None,
    },
    {
        "id": "no_viewport",
        "label": "No mobile viewport tag",
        "detail": assessment_issues[1],
        "severity": "high",
        "category": "mobile",
        "count": None,
    },
    {
        "id": "slow_lcp",
        "label": "Largest Contentful Paint poor",
        "detail": assessment_issues[2],
        "severity": "high",
        "category": "performance",
        "count": None,
    },
]

score, tier, factors, coverage = scoring.score_lead(
    has_website=True,
    category_scores={
        "performance": 34,
        "accessibility": 72,
        "best-practices": 66,
        "seo": 50,
    },
)

lead = Lead(
    company_name="VanderBerg Advocaten",
    industry="Legal",
    country="NL",
    city="Amsterdam",
    address="Keizersgracht 421, 1016 EK Amsterdam, Netherlands",
    phone="+31 20 555 3820",
    website_url="https://vanderberg-advocaten.nl",
    has_website=True,
    performance_score=34,
    accessibility_score=72,
    best_practices_score=66,
    seo_score=50,
    score_coverage=coverage,
    mobile_friendly=False,
    has_viewport=False,
    has_ssl=False,
    assessment_issues=assessment_issues,
    assessment_findings=assessment_findings,
    assessment_tool_notes=[],
    assessed_at=datetime.utcnow(),
    social_profiles={"linkedin": "https://linkedin.com/company/vanderberg-advocaten"},
    lead_score=score,
    lead_score_tier=tier,
    score_factors=factors,
    status=LeadStatus.NEW,
)

dm = DecisionMaker(
    name="Willem van der Berg",
    title="Managing Partner & Founder",
    email="willem@vanderberg-advocaten.nl",
    email_verified=False,
    linkedin_search_url=linkedin_search_url("VanderBerg Advocaten"),
)
lead.decision_makers.append(dm)

db.add(lead)
db.commit()
db.refresh(lead)

tier_display = lead.lead_score_tier.value if hasattr(lead.lead_score_tier, "value") else lead.lead_score_tier
print(f"Created test lead #{lead.id}: {lead.company_name} — score {lead.lead_score} ({tier_display})")
print(f"Open it at: http://127.0.0.1:8000/lead-detail.html?id={lead.id}")

db.close()
