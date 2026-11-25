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
from db.models import Lead, LeadStatus  # noqa: E402 (registers every table)
from fastapi import HTTPException  # noqa: E402
from routers import leads as leads_router  # noqa: E402
from modules import website_lookup # noqa: E402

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
    if "original_find" in stubs:
        leads_router.website_lookup.find_website = stubs["original_find"]


def capture_originals():
    return {
        "original_settings": leads_router.get_app_settings,
        "original_assess": leads_router.site_assessment.assess_website,
        "original_enrichment": leads_router.enrichment.find_company_emails,
        "original_sleep": leads_router._sleep,
        "original_find": leads_router.website_lookup.find_website,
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


async def test_respects_country_industry_status_filters():
    print("\n=== 3b. Refresh respects Ledger country/industry/status filters ===")
    db = fresh_db()
    # All four match the no_ssl issue (has_ssl=False); only one matches the
    # country/industry/status scope copied from the Ledger.
    retail_gb = add_lead(
        db, "Retail GB", url="https://retail-gb.example", has_website=True,
        country="GB", industry="retail", status=LeadStatus.NEW, has_ssl=False,
        assessment_findings=[{"id": "no_ssl", "category": "error"}],
    )
    add_lead(
        db, "Retail US", url="https://retail-us.example", has_website=True,
        country="US", industry="retail", status=LeadStatus.NEW, has_ssl=False,
        assessment_findings=[{"id": "no_ssl", "category": "error"}],
    )
    add_lead(
        db, "Hospitality GB", url="https://hosp-gb.example", has_website=True,
        country="GB", industry="hospitality", status=LeadStatus.NEW, has_ssl=False,
        assessment_findings=[{"id": "no_ssl", "category": "error"}],
    )
    add_lead(
        db, "Retail GB Contacted", url="https://retail-contacted.example", has_website=True,
        country="GB", industry="retail", status=LeadStatus.CONTACTED, has_ssl=False,
        assessment_findings=[{"id": "no_ssl", "category": "error"}],
    )

    originals = capture_originals()
    seen_urls = []

    async def assess(url, **kwargs):
        seen_urls.append(url)
        return dict(ASSESSMENT)

    stubs = {}
    settings = install_stubs(stubs, assess, [], [])
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(
            issue="no_ssl", country="gb", industry="Retail", status="New", db=db
        )
    finally:
        restore(originals)

    check(result["total"] == 1, f"only the matching Ledger-scoped lead is selected (got {result['total']})")
    check(seen_urls == ["https://retail-gb.example"], f"only that lead is re-checked (got {seen_urls})")
    check(result["refreshed"] == 1, "the scoped lead was refreshed")
    db.expire_all()
    check(db.get(Lead, retail_gb.id).has_website is True, "scoped lead updated")



async def test_new_finding_issues_are_shared_between_ledger_and_refresh():
    print("\n=== 4. New finding issues filter the Ledger AND the refresh identically ===")
    cases = [
        ("page_error", {"id": "page_error", "category": "error"}, "https://page.example"),
        ("page_errors", {"id": "js_errors", "category": "error"}, "https://js.example"),
        ("slow_lcp", {"id": "slow_lcp", "category": "performance"}, "https://lcp.example"),
        ("blocking_time", {"id": "blocking_time", "category": "performance"}, "https://block.example"),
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

    # Filters that can never select a lead with a sellable defect were retired
    # from both dropdowns. The API must refuse them rather than quietly widen.
    db = fresh_db()
    add_lead(db, "Untouched Ltd", url="https://untouched.example", has_website=True)
    for retired in (
        "not_checked",
        "partly_unchecked",
        "js_errors",
        "accessibility",
        "seo",
        "layout_shift",
        "no_viewport",
    ):
        try:
            leads_router.list_leads(issue=retired, db=db)
            raised = None
        except leads_router.HTTPException as exc:
            raised = exc
        check(
            raised is not None and raised.status_code == 400,
            f"retired filter '{retired}' is refused with 400",
        )

    # The pitch list must contain only leads with a confirmed, sellable defect:
    # a real measurement or a stored finding. An unknown ("not checked") is not
    # a defect, and neither is a note about a check that failed to run.
    db = fresh_db()
    slow = add_lead(db, "Slow Ltd", url="https://slow.example", has_website=True, performance_score=31)
    broken = add_lead(
        db,
        "Broken Ltd",
        url="https://broken.example",
        has_website=True,
        assessment_findings=[{"id": "page_error", "category": "error"}],
    )
    no_site = add_lead(db, "No Site Ltd", has_website=False)
    add_lead(db, "Fine Ltd", url="https://fine.example", has_website=True, performance_score=94)
    add_lead(db, "Unknown Ltd", url="https://unknown.example", has_website=True)
    add_lead(
        db,
        "Notes Only Ltd",
        url="https://notes.example",
        has_website=True,
        performance_score=88,
        assessment_tool_notes=["SSL certificate could not be verified from this computer."],
    )
    add_lead(
        db,
        "Tidy Ltd",
        url="https://tidy.example",
        has_website=True,
        assessment_findings=[{"id": "missing_alt", "category": "accessibility"}],
    )
    # A slow largest image on an otherwise fast site is not sellable: the owner
    # checks, sees a site scoring 78, and stops believing the email.
    add_lead(
        db,
        "Lcp Only Ltd",
        url="https://lcponly.example",
        has_website=True,
        performance_score=78,
        assessment_findings=[{"id": "slow_lcp", "category": "performance"}],
    )
    pitched = {lead.id for lead in leads_router.list_leads(issue="pitchable", db=db)}
    check(
        pitched == {slow.id, broken.id, no_site.id},
        f"pitchable holds only sellable defects (got {sorted(pitched)})",
    )
    check(
        all(
            lead.has_website is False
            or (lead.performance_score is not None and lead.performance_score < 50)
            or any(f.get("id") == "page_error" for f in (lead.assessment_findings or []))
            for lead in leads_router.list_leads(issue="pitchable", db=db)
        ),
        "every pitchable lead has a confirmed defect behind it",
    )

    try:
        leads_router.list_leads(issue="not_a_real_issue", db=db)
        check(False, "unknown issue is rejected by the Ledger")
    except HTTPException as exc:
        check(exc.status_code == 400, "unknown issue gets HTTP 400 from the Ledger")

    try:
        leads_router.list_leads(issue="mobile_fail", db=db)
        check(False, "the dead mobile_fail filter is gone from the Ledger")
    except HTTPException as exc:
        check(exc.status_code == 400, "dead mobile_fail filter no longer resolves")


async def test_website_discovery_for_no_website_leads():
    print("\n=== 8. Missing websites can be found, but only after a real check ===")

    # A search hit that survives the live check is saved as a real URL.
    db = fresh_db()
    found = add_lead(db, "Found Ltd", url=None, has_website=False)
    originals = capture_originals()
    stubs = {}
    settings = install_stubs(stubs)

    async def fake_find(name, city, country, api_key, request_delay=0.01):
        return "https://found.example"

    seen_urls = []

    async def assess(url, **kwargs):
        seen_urls.append(url)
        return dict(ASSESSMENT)

    leads_router.website_lookup.find_website = fake_find
    leads_router.site_assessment.assess_website = assess
    settings.brave_search_api_key = "search-key"
    try:
        result = await leads_router.refresh_all_leads(issue="no_website", discover_missing=True, db=db)
    finally:
        restore(originals)
    db.refresh(found)
    check(result["discovered"] == 1, f"verified website reported as discovered (got {result['discovered']})")
    check(seen_urls == ["https://found.example"], f"found URL is really assessed (got {seen_urls})")
    check(found.website_url == "https://found.example", "verified website is saved on the lead")
    check(found.has_website is True, "lead now has a confirmed website")

    # A candidate that fails the live check must not overwrite the lead.
    db = fresh_db()
    dead = add_lead(db, "Dead Ltd", url=None, has_website=False)
    originals = capture_originals()
    stubs = {}
    settings = install_stubs(stubs)
    leads_router.website_lookup.find_website = fake_find

    async def failed_assess(url, **kwargs):
        return dict(ASSESSMENT, has_website=False, performance_score=None)

    leads_router.site_assessment.assess_website = failed_assess
    settings.brave_search_api_key = "search-key"
    try:
        result = await leads_router.refresh_all_leads(issue="no_website", discover_missing=True, db=db)
    finally:
        restore(originals)
    db.refresh(dead)
    check(result["discovered"] == 0, "unconfirmed candidate is not counted as discovered")
    check(result["failed"] == 1, "unconfirmed candidate is reported as failed")
    check(dead.website_url is None, "unverified URL is not saved")

    # Without an API key, the batch stays honest instead of going silent.
    db = fresh_db()
    add_lead(db, "No Key Ltd", url=None, has_website=False)
    originals = capture_originals()
    stubs = {}
    settings = install_stubs(stubs)
    leads_router.website_lookup.find_website = leads_router.website_lookup.find_website
    settings.brave_search_api_key = None
    try:
        result = await leads_router.refresh_all_leads(issue="no_website", discover_missing=True, db=db)
    finally:
        restore(originals)
    check(result["skipped"] == 1, f"missing search key leaves lead skipped (got {result['skipped']})")


async def test_web_candidate_must_match_host_and_be_live():
    print("\n=== 8b. Web candidates need a matching host and live evidence ===")
    # A full business-name match in a review site's title is not enough.
    tokens = website_lookup._name_tokens("Oak Dental Care")
    review = {
        "url": "https://www.consumeraffairs.com/dentists/oak-dental-care.html",
        "title": "Oak Dental Care reviews | consumeraffairs.com",
    }
    check(
        website_lookup._score_result(review, "Oak Dental Care", tokens) == 0,
        "a title-only full-name match on an unrelated host scores zero"
    )
    own_site = {
        "url": "https://oakdentalcare.com",
        "title": "Oak Dental Care — Family Dentist",
    }
    check(
        website_lookup._score_result(own_site, "Oak Dental Care", tokens) >= 3,
        "a hostname containing a distinctive name token can score"
    )

    db = fresh_db()
    lead = add_lead(db, "Oak Dental Care", url="", has_website=False, lead_score=100)

    async def unverified_assess(url, **kwargs):
        # Syntactically valid URL, but nothing proved the site is live.
        return dict(
            ASSESSMENT,
            has_website=True,
            has_ssl=None,
            has_viewport=None,
            performance_score=None,
            accessibility_score=None,
            best_practices_score=None,
            seo_score=None,
        )

    originals = capture_originals()
    stubs = {}
    settings = install_stubs(
        stubs,
        unverified_assess,
        lambda company, **kwargs: ["https://oakdentalcare.com"],
        [],
    )
    settings.brave_search_api_key = "brave-key"
    leads_router.get_app_settings = lambda _db: settings

    try:
        result = await leads_router.refresh_all_leads(discover_missing=True, db=db)
    finally:
        restore(originals)

    check(result["discovered"] == 0, "an unverified candidate is not reported as discovered")
    check(result["failed"] == 1, "the failed live check is reported honestly")
    db.expire_all()
    saved = db.get(Lead, lead.id)
    check(not (saved.website_url or "").strip(), "no unverified URL was saved to the lead")
    check(saved.has_website is False, "the lead's confirmed no-website state was not overwritten")


async def test_no_website_batch_waits_only_between_real_calls():
    print("\n=== 9. No-website lookup does not wait twice per lead ===")
    db = fresh_db()
    for name in ("One Ltd", "Two Ltd", "Three Ltd"):
        add_lead(db, name, has_website=False)

    originals = capture_originals()
    sleeps = []
    stubs = {}
    settings = install_stubs(stubs, sleeps=sleeps)
    settings.brave_search_api_key = "search-key"
    leads_router.get_app_settings = lambda _db: settings

    async def fake_find(name, city, country, api_key):
        return None

    leads_router.website_lookup.find_website = fake_find
    try:
        result = await leads_router.refresh_all_leads(issue="no_website", discover_missing=True, db=db)
    finally:
        restore(originals)

    check(result["skipped"] == 3, "all three no-match leads are skipped honestly")
    check(
        len(sleeps) == 2,
        f"one delay between three real searches, never after the last (got {len(sleeps)})",
    )
    check(all(delay == 0.01 for delay in sleeps), "the configured delay is still honoured")

    # With no key there is no network call at all, so there must be no waiting.
    db = fresh_db()
    add_lead(db, "No Key Ltd", has_website=False)
    originals = capture_originals()
    sleeps = []
    stubs = {}
    settings = install_stubs(stubs, sleeps=sleeps)
    settings.brave_search_api_key = None
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(issue="no_website", discover_missing=True, db=db)
    finally:
        restore(originals)
    check(result["skipped"] == 1, "missing key leaves the no-website lead skipped")
    check(sleeps == [], "no Brave call means no pointless delay")


async def test_reports_how_much_the_filter_cleared():
    print("\n=== 10. The run reports what stayed in the filter ===")
    db = fresh_db()
    add_lead(db, "Fixed SSL Ltd", url="https://fixed.example", has_ssl=False)
    add_lead(db, "Also Fixed Ltd", url="https://also-fixed.example", has_ssl=False)

    originals = capture_originals()
    async def assess_fixed(url, **kwargs):
        return dict(ASSESSMENT)  # has_ssl=True: the site really does have SSL now

    stubs = {}
    settings = install_stubs(stubs, assess_fixed, [], [])
    leads_router.get_app_settings = lambda _db: settings
    try:
        result = await leads_router.refresh_all_leads(issue="no_ssl", db=db)
    finally:
        restore(originals)
    check(result["total"] == 2, f"both matching leads were selected (got {result['total']})")
    check(result["cleared"] == 2, f"leads that left the filter are counted (got {result['cleared']})")
    check(result["remaining"] == 0, f"the filtered view really is empty now (got {result['remaining']})")

    # The other half of the same claim: a re-check that measures the same
    # problem must never report the view as emptied.
    db2 = fresh_db()
    add_lead(db2, "Still Broken Ltd", url="https://broken.example", has_ssl=False)
    broken = dict(ASSESSMENT, has_ssl=False)

    async def assess_broken(url, **kwargs):
        return dict(broken)

    originals = capture_originals()
    stubs2 = {}
    settings2 = install_stubs(stubs2, assess_broken, [], [])
    leads_router.get_app_settings = lambda _db: settings2
    try:
        result = await leads_router.refresh_all_leads(issue="no_ssl", db=db2)
    finally:
        restore(originals)
    check(result["cleared"] == 0, f"nothing is claimed cleared when the problem is unchanged (got {result['cleared']})")
    check(result["remaining"] == 1, f"the lead is still counted in the filter (got {result['remaining']})")


async def main():
    print("=== Refresh-all backend regression tests ===")
    await test_skips_unchecked_leads()
    await test_failure_is_isolated_and_delay_between_attempts()
    await test_issue_filter_and_double_start_guard()
    await test_respects_country_industry_status_filters()
    await test_new_finding_issues_are_shared_between_ledger_and_refresh()
    await test_website_discovery_for_no_website_leads()
    await test_web_candidate_must_match_host_and_be_live()
    await test_no_website_batch_waits_only_between_real_calls()
    await test_reports_how_much_the_filter_cleared()
    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
