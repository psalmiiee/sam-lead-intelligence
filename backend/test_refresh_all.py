"""
Regression tests for the bulk Refresh Leads endpoint.

Run: backend\\venv\\Scripts\\python.exe -s backend\\test_refresh_all.py

The critical invariant: assess_website(None) means "a human confirmed there
is no website". Most LocationIQ leads have a blank URL and has_website=None
(not checked). A bulk refresh must NEVER send those leads into assess_website.
"""
import asyncio
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db.database import Base  # noqa: E402
from db.models import Lead  # noqa: E402  (registers every table)
from fastapi import HTTPException  # noqa: E402
from routers import leads as leads_router  # noqa: E402

passed = 0
failed = 0


def check(cond, label, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(" PASS ", label)
    else:
        failed += 1
        print(" FAIL ", label, f"({detail})" if detail else "")


def fresh_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def add_lead(db, name, url=None, has_website=None, **kwargs):
    values = dict(
        company_name=name,
        country="GB",
        website_url=url,
        has_website=has_website,
        has_screenshot=False,
    )
    values.update(kwargs)
    lead = Lead(**values)
    db.add(lead)
    db.commit()
    return lead


ASSESSMENT = {
    "has_website": True,
    "performance_score": 72,
    "accessibility_score": 90,
    "best_practices_score": 88,
    "seo_score": 95,
    "mobile_friendly": None,
    "has_viewport": True,
    "has_ssl": True,
    "assessment_issues": [],
    "assessment_findings": [],
    "assessment_tool_notes": [],
    "website_screenshot": None,
}


def install_stubs(monkeypatch_target, assess_fn=None, sleeps=None, enrichment_calls=None):
    settings = SimpleNamespace(
        pagespeed_api_key="key",
        hunter_api_key="key",
        request_delay_seconds=0.01,
        follow_up_reminder_days=14,
    )
    monkeypatch_target["get_app_settings"] = lambda db: settings

    async def default_assess(url, **kwargs):
        return dict(ASSESSMENT)

    monkeypatch_target["assess"] = assess_fn or default_assess
    leads_router.site_assessment.assess_website = monkeypatch_target["assess"]

    async def record_sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)

    leads_router._sleep = record_sleep

    async def record_enrichment(*args, **kwargs):
        if enrichment_calls is not None:
            enrichment_calls.append(args)
        return []

    leads_router.enrichment.find_company_emails = record_enrichment
    return settings


def restore(stubs):
    leads_router.get_app_settings = stubs["original_settings"]
    leads_router.site_assessment.assess_website = stubs["original_assess"]
    leads_router.enrichment.find_company_emails = stubs["original_enrichment"]
    leads_router._sleep = stubs["original_sleep"]


def capture_originals():
    return {
        "original_settings": leads_router.get_app_settings,
        "original_assess": leads_router.site_assessment.assess_website,
        "original_enrichment": leads_router.enrichment.find_company_emails,
        "original_sleep": leads_router._sleep,
    }


async def test_skips_unchecked_leads():
    print("\n=== 1. Blank URLs are skipped, not turned into confirmed no-website ===")
    db = fresh_db()
    unchecked = add_lead(db, "Unchecked Ltd")           # URL None, has_website None
    confirmed = add_lead(db, "Confirmed Ltd", has_website=False)
    checked = add_lead(db, "Checked Ltd", url="https://checked.example")
    deleted = add_lead(db, "Deleted Ltd", url="https://deleted.example", deleted_at=datetime(2026, 1, 1))

    seen_urls = []
    sleeps = []
    enrichment_calls = []
    originals = capture_originals()

    async def assess(url, **kwargs):
        seen_urls.append(url)
        return dict(ASSESSMENT)

    stubs = {}
    settings = install_stubs(stubs, assess, sleeps, enrichment_calls)
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(issue=None, db=db)
    finally:
        restore(originals)

    check(result["total"] == 3, f"soft-deleted lead excluded (total {result['total']})")
    check(result["refreshed"] == 1, f"one lead with a URL was refreshed (got {result['refreshed']})")
    check(result["skipped"] == 2, f"two blank-URL leads were skipped (got {result['skipped']})")
    check(result["failed"] == 0, "no failures")
    check(seen_urls == ["https://checked.example"], f"only the saved URL was assessed (got {seen_urls})")

    db.expire_all()
    check(db.get(Lead, unchecked.id).has_website is None, "unchecked lead is STILL has_website=None")
    check(db.get(Lead, confirmed.id).has_website is False, "confirmed no-website lead is unchanged")
    check(db.get(Lead, checked.id).has_website is True, "the checked lead was updated")
    check(db.get(Lead, checked.id).lead_score is not None, "the checked lead has a new score")
    check(enrichment_calls == [], "no Hunter enrichment during a website-only refresh")
    check(sleeps == [], "no delay after the final attempted lead")
    check(all("company_name" in r for r in result["results"]), "every result names its lead")


async def test_failure_is_isolated_and_delay_between_attempts():
    print("\n=== 2. One bad lead does not stop the batch; delay is INSIDE the loop ===")
    db = fresh_db()
    first = add_lead(db, "First Ltd", url="https://one.example")
    bad = add_lead(db, "Bad Ltd", url="https://two.example")
    third = add_lead(db, "Third Ltd", url="https://three.example")

    seen_urls = []
    sleeps = []
    enrichment_calls = []
    originals = capture_originals()

    async def assess(url, **kwargs):
        seen_urls.append(url)
        if "two.example" in url:
            raise RuntimeError("simulated PageSpeed timeout")
        return dict(ASSESSMENT)

    stubs = {}
    settings = install_stubs(stubs, assess, sleeps, enrichment_calls)
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(issue=None, db=db)
    finally:
        restore(originals)

    check(result["refreshed"] == 2, f"leads after the failure still refreshed (got {result['refreshed']})")
    check(result["failed"] == 1, "the bad lead was reported as failed")
    check(seen_urls == ["https://one.example", "https://two.example", "https://three.example"],
          f"all three were attempted in order ({seen_urls})")
    check(len(sleeps) == 2, f"delay between attempts only, not after the last (got {len(sleeps)})")
    failure = next(r for r in result["results"] if r["status"] == "failed")
    check(failure["company_name"] == "Bad Ltd", "the failed lead is named")
    check("simulated PageSpeed timeout" in failure["error"], "the failure reason is readable")
    db.expire_all()
    check(db.get(Lead, bad.id).website_url == "https://two.example", "the failed lead keeps its saved URL")
    check(db.get(Lead, first.id).has_website is True, "the earlier commit survived")
    check(db.get(Lead, third.id).has_website is True, "the later commit survived")


async def test_issue_filter_and_double_start_guard():
    print("\n=== 3. Issue filter and double-start guard ===")
    db = fresh_db()
    add_lead(db, "No SSL Ltd", url="https://ssl.example", has_ssl=False)
    add_lead(db, "Healthy Ltd", url="https://ok.example", has_ssl=True)

    originals = capture_originals()
    seen_urls = []
    enrichment_calls = []

    async def assess(url, **kwargs):
        seen_urls.append(url)
        return dict(ASSESSMENT)

    stubs = {}
    settings = install_stubs(stubs, assess, [], enrichment_calls)
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(issue="no_ssl", db=db)
        check(result["total"] == 1, f"issue filter selects only matching leads (got {result['total']})")
        check(seen_urls == ["https://ssl.example"], f"only the matching URL was assessed ({seen_urls})")

        try:
            await leads_router.refresh_all_leads(issue="needs_followup", db=db)
            check(False, "Ledger-only issue is rejected")
        except HTTPException as exc:
            check(exc.status_code == 400, "Ledger-only issue gets HTTP 400")

        await leads_router._refresh_lock.acquire()
        try:
            try:
                await leads_router.refresh_all_leads(issue=None, db=db)
                check(False, "a second concurrent refresh is rejected")
            except HTTPException as exc:
                check(exc.status_code == 409, "a second concurrent refresh gets HTTP 409")
        finally:
            leads_router._refresh_lock.release()
    finally:
        restore(originals)

    check(not leads_router._refresh_lock.locked(), "the lock is released after every run")



async def test_new_finding_issues_are_shared_between_ledger_and_refresh():
    print("\n=== 4. New finding issues filter the Ledger AND the refresh identically ===")
    cases = [
        ("page_error", {"id": "page_error", "category": "error"}, "https://page.example"),
        ("js_errors", {"id": "js_errors", "category": "error"}, "https://js.example"),
        ("no_viewport", {"id": "no_viewport", "category": "mobile"}, "https://mobile.example"),
        ("accessibility", {"id": "low_contrast", "category": "accessibility"}, "https://a11y.example"),
        ("seo", {"id": "no_title", "category": "seo"}, "https://seo.example"),
        ("slow_lcp", {"id": "slow_lcp", "category": "performance"}, "https://lcp.example"),
    ]
    for issue, finding, url in cases:
        db = fresh_db()
        matching = add_lead(
            db, "Matching Ltd", url=url, has_website=True, assessment_findings=[finding]
        )
        add_lead(
            db,
            "Other Ltd",
            url="https://other.example",
            has_website=True,
            assessment_findings=[{"id": "layout_shift", "category": "performance"}],
        )
        listed = leads_router.list_leads(issue=issue, db=db)
        check(
            [lead.id for lead in listed] == [matching.id],
            f"Ledger '{issue}' selects only the matching lead",
        )

        seen = []
        originals = capture_originals()

        async def assess(seen_url, **kwargs):
            seen.append(seen_url)
            return dict(ASSESSMENT)

        stubs = {}
        settings = install_stubs(stubs, assess, [], [])
        leads_router.get_app_settings = lambda _db: settings
        try:
            result = await leads_router.refresh_all_leads(issue=issue, db=db)
        finally:
            restore(originals)
        check(result["total"] == 1, f"refresh '{issue}' selects the same lead (got {result['total']})")
        check(seen == [url], f"refresh '{issue}' re-checks only that URL (got {seen})")

    db = fresh_db()
    unchecked = add_lead(db, "Unchecked Ltd", has_website=None)
    add_lead(db, "Checked Ltd", has_website=True)
    check(
        [lead.id for lead in leads_router.list_leads(issue="not_checked", db=db)] == [unchecked.id],
        "not_checked finds only leads with has_website=None",
    )

    db = fresh_db()
    partly = add_lead(
        db, "Partly Ltd", url="https://partly.example", assessment_tool_notes=["PageSpeed timed out"]
    )
    add_lead(db, "Clear Ltd", url="https://clear.example", assessment_tool_notes=[])
    check(
        [lead.id for lead in leads_router.list_leads(issue="partly_unchecked", db=db)] == [partly.id],
        "partly_unchecked finds leads with tool notes but no invented findings",
    )

    try:
        leads_router.list_leads(issue="not_a_real_issue", db=db)
        check(False, "unknown issue is rejected by the Ledger")
    except HTTPException as exc:
        check(exc.status_code == 400, "unknown issue gets HTTP 400 from the Ledger")


async def main():
    print("=== Refresh-all backend regression tests ===")
    await test_skips_unchecked_leads()
    await test_failure_is_isolated_and_delay_between_attempts()
    await test_issue_filter_and_double_start_guard()
    await test_new_finding_issues_are_shared_between_ledger_and_refresh()
    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
