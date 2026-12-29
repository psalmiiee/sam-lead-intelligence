import asyncio
import json
import time

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload

from db.config_service import get_app_settings
from db.database import commit_or_rollback, get_db
from db.models import DecisionMaker, DealOutcome, Lead, LeadActivity, LeadStatus, SuppressionEntry
from modules import discovery, enrichment, outreach, own_site, scoring, site_assessment, website_lookup, repair_manifest
from modules.discovery import DiscoveryNotConfigured, DiscoveryRequestFailed
from modules.enrichment import EnrichmentFailed, EnrichmentNotConfigured
from modules.outreach import OutreachComplianceNotConfigured
from modules.screenshots import decode_data_uri
from modules.urls import normalize_website_url
from modules.website_lookup import SearchFailed, SearchNotConfigured
from schemas import ActivityOut, BulkLeadIds, BulkStatusUpdate, DecisionMakerUpdate, DiscoverRequest, LeadOut, LeadUpdate


def _log_activity(db: Session, lead_id: int, event_type: str, description: str):
    """
    Writes one real activity entry. Called at the exact point each event
    happens — never inferred or backfilled. Does NOT commit; callers batch
    this into their own commit so one failed activity write can't leave a
    lead half-updated.
    """
    db.add(LeadActivity(lead_id=lead_id, event_type=event_type, description=description))

router = APIRouter(prefix="/api/leads", tags=["leads"])

def _pitch_strength():
    """
    How strong the pitch is: the tier of the most visible CONFIRMED defect.

    This is NOT the lead score. lead_score estimates how attractive a business
    looks (industry, size, deal value) and is null whenever the site could not
    be measured — so a shop with a dead website scores nothing and sorts to the
    bottom of a score sort, which is exactly backwards for sending. Ordering
    by what was actually proven puts it first instead.

    Tiered by how undeniable the problem is to the owner:
      0 site offline / domain does not resolve / connection refused
      1 browser security warning (no SSL, mixed content)
      2 site unusable on a phone (no viewport)
      3 slow page (a measured delay, or a performance score under 50)
      4 scripts throwing errors on the page
      5 only lesser findings (contrast, alt text, meta description, links)

    Slow outranks broken scripts on purpose: a page that takes 18 seconds is
    something the owner can watch happen themselves and cannot argue with,
    whereas one console error is easy to dismiss as harmless. A lead with both
    takes the stronger tier, so it is not pushed down by the weaker symptom.

    Only confirmed findings reach the pitch list in the first place, so a tier
    here never claims an unknown check failed.
    """
    findings = func.coalesce(Lead.assessment_findings, "")
    return case(
        (findings.like('%"site_offline"%'), 0),
        (
            Lead.has_ssl.is_(False)
            | findings.like('%"no_ssl"%')
            | findings.like('%"not_https"%'),
            1,
        ),
        (
            Lead.has_viewport.is_(False) | findings.like('%"no_viewport"%'),
            2,
        ),
        (
            findings.like('%"slow_lcp"%')
            | (Lead.performance_score.isnot(None) & (Lead.performance_score < 50)),
            3,
        ),
        (findings.like('%"js_errors"%'), 4),
        else_=5,
    )


SORT_OPTIONS = {
    "date_desc": lambda: (Lead.created_at.desc(),),
    "date_asc": lambda: (Lead.created_at.asc(),),
    "score_desc": lambda: (Lead.lead_score.desc().nullslast(),),
    "score_asc": lambda: (Lead.lead_score.asc().nullsfirst(),),
    "name_asc": lambda: (Lead.company_name.asc(),),
    "name_desc": lambda: (Lead.company_name.desc(),),
    # Strongest pitch first. Inside the slow tier the worst score leads, so a
    # 18/100 page precedes a 48/100 one; names are the last, stable tiebreak.
    "pitch_desc": lambda: (
        _pitch_strength(),
        Lead.performance_score.asc().nullslast(),
        Lead.lead_score.desc().nullslast(),
        Lead.company_name.asc(),
    ),
}

# Maps an issue-type filter value to the real CONFIRMED-finding condition
# it represents. Deliberately checks for False specifically (never None/
# "not checked") — see the has_website three-state model elsewhere in this
# codebase for why that distinction matters.
# One definition of every issue, used by BOTH the Ledger filter and the bulk
# refresh. Keeping them separate was how the refresh ended up re-checking the
# wrong leads: a new finding existed in the Ledger but not in the refresh.
# SQL-backed issues stay here; JSON-finding issues are listed below.
ISSUE_FILTERS = {
    "no_website": lambda: Lead.has_website.is_(False),
    "no_ssl": lambda: Lead.has_ssl.is_(False),
    "low_performance": lambda: (Lead.performance_score.isnot(None)) & (Lead.performance_score < 50),
    "no_email": lambda: ~Lead.decision_makers.any(DecisionMaker.email.isnot(None)),
}

# The pitch list: a defect the owner can see, that a developer can fix without
# their cooperation, and that costs the business money. Every entry is a
# CONFIRMED measurement or a stored finding — never an unknown, and never a
# note about a check that failed to run.
#
# A slow largest image (slow_lcp) is deliberately NOT here. It was measured on
# 46 leads whose sites otherwise score 52-94, where the owner would check, see
# a fast site, and disbelieve the email. A pitch has to be a defect they will
# agree is a defect: no site, no padlock, unusable on a phone, a page that does
# not load, or a Google mobile score under 50.
PITCH_FINDING_IDS = {"page_error", "not_https", "site_offline"}


def _pitchable_columns():
 """SQL part of the pitch list: confirmed defects held in plain columns."""
 return (
  Lead.has_website.is_(False)
  | Lead.has_ssl.is_(False)
  | Lead.has_viewport.is_(False)
  | ((Lead.performance_score.isnot(None)) & (Lead.performance_score < 50))
 )


def _ids_with_findings(db, wanted_ids):
 """Lead ids whose stored findings include any of the given ids."""
 found = []
 for lead_id, findings in db.query(Lead.id, Lead.assessment_findings).all():
  for finding in _json_list(findings):
   if isinstance(finding, dict) and finding.get("id") in wanted_ids:
    found.append(lead_id)
    break
 return found

# Finding ids from modules/site_findings.py that can be filtered on directly.
# The ids are stable; the human wording lives in the HTML dropdowns only.
FINDING_ID_ISSUES = {
    "page_error": {"page_error"},
    "site_offline": {"site_offline"},
    "not_https": {"not_https"},
    "slow_lcp": {"slow_lcp"},
    "blocking_time": {"blocking_time"},
    "no_title": {"no_title"},
    "no_meta_description": {"no_meta_description"},
    "no_lang": {"no_lang"},
    "missing_alt": {"missing_alt"},
    "low_contrast": {"low_contrast"},
    "unlabelled_links": {"unlabelled_links"},
    "vague_link_text": {"vague_link_text"},
    "uncrawlable_links": {"uncrawlable_links"},
}

# Broader groups matching a finding's category, not a single id.
FINDING_CATEGORY_ISSUES = {
    "page_errors": {"error"},
}

# Filters whose data lives in a JSON column. Python-side matching keeps this
# working on both SQLite and any future Postgres database without vendor SQL.
JSON_ISSUES = set(FINDING_ID_ISSUES) | set(FINDING_CATEGORY_ISSUES)


def _json_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def _ids_for_json_issue(db, issue):
    wanted_ids = FINDING_ID_ISSUES.get(issue)
    wanted_categories = FINDING_CATEGORY_ISSUES.get(issue)
    matching = []

    rows = db.query(Lead.id, Lead.assessment_findings).all()
    for lead_id, findings in rows:
        for finding in _json_list(findings):
            if not isinstance(finding, dict):
                continue
            if wanted_ids and finding.get("id") in wanted_ids:
                matching.append(lead_id)
                break
            if wanted_categories and finding.get("category") in wanted_categories:
                matching.append(lead_id)
                break
    return matching


def apply_issue_filter(query, issue, db, *, allow_followup=True):
    """Apply one issue value to a Lead query. Raises 400 for unknown values."""
    if issue == "needs_followup":
        if not allow_followup:
            raise HTTPException(
                status_code=400,
                detail="needs_followup is a Ledger reminder filter, not a website issue",
            )
        # Depends on a live Config value rather than a fixed column condition.
        app_settings = get_app_settings(db)
        cutoff = datetime.utcnow() - timedelta(days=app_settings.follow_up_reminder_days)
        return query.filter(Lead.status == "Contacted", Lead.status_changed_at < cutoff)

    if issue == "pitchable":
        # Union of the confirmed column defects and the two findings that make
        # a site worth emailing about. A lead only has to match one.
        ids = set(_ids_with_findings(db, PITCH_FINDING_IDS))
        ids.update(
            lead_id
            for (lead_id,) in db.query(Lead.id).filter(_pitchable_columns()).all()
        )
        # A defect measured on a directory, a marketplace or head office's chain
        # site is not this business's problem, so that address cannot be
        # pitched even though the measurement itself is real. NULL stays in:
        # "cannot tell" is not "not theirs".
        # Also exclude leads already contacted/responded/passed — "Worth Pitching"
        # means NEW leads only.
        return query.filter(
            Lead.id.in_(ids),
            Lead.website_is_own.isnot(False),
            Lead.status == "New"
        )

    condition = ISSUE_FILTERS.get(issue)
    if condition is not None:
        return query.filter(condition())

    if issue in JSON_ISSUES:
        return query.filter(Lead.id.in_(_ids_for_json_issue(db, issue)))

    raise HTTPException(status_code=400, detail=f"Unknown issue filter: {issue!r}")



@router.get("", response_model=list[LeadOut])
def list_leads(
    country: str | None = None,
    industry: str | None = None,
    min_score: int | None = None,
    status: str | None = None,
    issue: str | None = None,
    sort: str = "score_desc",
    include_deleted: bool = False,
    db: Session = Depends(get_db),
):
    query = db.query(Lead)

    # Soft-deleted leads are hidden from the normal Leads panel by default —
    # they only show up via GET /api/leads/deleted (Recently Deleted).
    if not include_deleted:
        query = query.filter(Lead.deleted_at.is_(None))

    if country:
        query = query.filter(Lead.country == country.upper())
    if industry:
        query = query.filter(Lead.industry == industry)
    if min_score is not None:
        query = query.filter(Lead.lead_score >= min_score)
    if status:
        query = query.filter(Lead.status == status)
    if issue:
        query = apply_issue_filter(query, issue, db)

    order_fn = SORT_OPTIONS.get(sort)
    if order_fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown sort option: {sort!r}")

    return query.order_by(*order_fn()).all()


@router.post("/restore-all")
def restore_all_deleted_leads(db: Session = Depends(get_db)):
    now = datetime.utcnow()
    leads = db.query(Lead).filter(Lead.deleted_at.isnot(None)).all()
    count = 0
    for lead in leads:
        lead.deleted_at = None
        count += 1
    commit_or_rollback(db, "restore all deleted leads")
    return {"restored": count}


@router.get("/deleted", response_model=list[LeadOut])
def list_deleted_leads(db: Session = Depends(get_db)):
    """
    Recently Deleted — soft-deleted leads only, newest-deleted first.
    Registered BEFORE /{lead_id} deliberately: a literal path like this one
    would otherwise be swallowed by the dynamic /{lead_id} route matching
    "deleted" as if it were an id. Same class of bug as the earlier
    /export-vs-/{lead_id} collision — see main.py's router-order comment.
    """
    return (
        db.query(Lead)
        .filter(Lead.deleted_at.isnot(None))
        .order_by(Lead.deleted_at.desc())
        .all()
    )


@router.post("/bulk-delete")
def bulk_delete_leads(payload: BulkLeadIds, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    count = (
        db.query(Lead)
        .filter(Lead.id.in_(payload.lead_ids), Lead.deleted_at.is_(None))
        .update({Lead.deleted_at: now}, synchronize_session=False)
    )
    commit_or_rollback(db, "the deletion")
    return {"deleted": count}


@router.post("/bulk-status")
def bulk_update_status(payload: BulkStatusUpdate, db: Session = Depends(get_db)):
    valid_statuses = {s.value for s in LeadStatus}
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status: {payload.status!r}")

    # Loaded individually (not a single bulk UPDATE) so each lead that
    # actually changes gets a real activity-log entry and an accurate
    # status_changed_at — a raw bulk UPDATE can't do either of those.
    leads = db.query(Lead).filter(Lead.id.in_(payload.lead_ids), Lead.deleted_at.is_(None)).all()
    now = datetime.utcnow()
    changed = 0
    for lead in leads:
        old_status = lead.status.value if hasattr(lead.status, "value") else lead.status
        if old_status == payload.status:
            continue
        _log_activity(db, lead.id, "status_change", f"Status changed from {old_status} to {payload.status} (bulk)")
        lead.status = payload.status
        lead.status_changed_at = now
        lead.updated_at = now
        changed += 1

    # Every lead in the selection commits together: either the whole bulk
    # change lands or none of it does, so a failure can't leave half the
    # selection updated.
    commit_or_rollback(db, "the new status")
    return {"updated": changed}


@router.get("/{lead_id}/screenshot")
def get_lead_screenshot(lead_id: int, db: Session = Depends(get_db)):
    """
    Serves the stored mobile-viewport screenshot as a real image, so the
    frontend can use a plain <img src>. Kept out of LeadOut on purpose —
    embedding ~tens of KB of base64 per lead in every list response would
    bloat the Leads panel for no reason.
    """
    # Load only the screenshot column to avoid full lead load
    row = db.query(Lead.has_screenshot, Lead.website_screenshot).filter(Lead.id == lead_id).first()
    if not row or not row.has_screenshot or not row.website_screenshot:
        raise HTTPException(status_code=404, detail="No screenshot for this lead")
    try:
        raw, media_type = decode_data_uri(row.website_screenshot)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=f"Stored screenshot is unreadable: {exc}") from exc
    return Response(content=raw, media_type=media_type)


from sqlalchemy import text

@router.get("/{lead_id}/screenshot-history")
def get_lead_screenshot_history(lead_id: int, db: Session = Depends(get_db)):
    """
    Returns the screenshot timeline for a lead — all archived screenshots
    from previous reassessments, plus the current one.
    """
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Get history from screenshot_history table
    rows = db.execute(
        text("""
        SELECT website_screenshot, assessed_at, performance_score, has_ssl, has_viewport, mobile_friendly, created_at
        FROM screenshot_history
        WHERE lead_id = :lead_id
        ORDER BY assessed_at DESC
        """),
        {"lead_id": lead_id}
    ).fetchall()

    history = []
    for row in rows:
        screenshot, assessed_at, perf, ssl, viewport, mobile, created_at = row
        if screenshot:
            try:
                raw, media_type = decode_data_uri(screenshot)
                history.append({
                    "screenshot": screenshot,
                    "assessed_at": assessed_at,
                    "created_at": created_at,
                    "performance_score": perf,
                    "has_ssl": ssl,
                    "has_viewport": viewport,
                    "mobile_friendly": mobile,
                    "media_type": media_type,
                })
            except ValueError:
                pass  # skip corrupt entries

    # Also include current screenshot if different from latest history
    if lead.has_screenshot and lead.website_screenshot:
        current_screenshot = lead.website_screenshot
        # Check if this is already in history (latest entry)
        if not history or history[0]["screenshot"] != current_screenshot:
            try:
                raw, media_type = decode_data_uri(current_screenshot)
                history.insert(0, {
                    "screenshot": current_screenshot,
                    "assessed_at": lead.assessed_at,
                    "created_at": lead.assessed_at,
                    "performance_score": lead.performance_score,
                    "has_ssl": lead.has_ssl,
                    "has_viewport": lead.has_viewport,
                    "mobile_friendly": lead.mobile_friendly,
                    "media_type": media_type,
                })
            except ValueError:
                pass

    return history


@router.get("/{lead_id}/activity", response_model=list[ActivityOut])
def get_lead_activity(lead_id: int, db: Session = Depends(get_db)):
    """
    Real, append-only history — status changes, outreach drafts generated,
    reassessments, suppress/restore. Every entry here was written at the
    exact point that event happened (see _log_activity's call sites
    throughout this file); nothing is inferred or backfilled.
    """
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return (
        db.query(LeadActivity)
        .filter(LeadActivity.lead_id == lead_id)
        .order_by(LeadActivity.created_at.desc())
        .all()
    )


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(Lead).options(joinedload(Lead.decision_makers)).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.get("/{lead_id}/repair-manifest")
def get_repair_manifest(lead_id: int, platform: str = "all", db: Session = Depends(get_db)):
    """
    Generate a repair manifest for a lead's detected website issues.

    Returns platform-specific actionable steps to fix each finding.
    Platform options: all, wordpress, static_site, cloudflare, nginx, apache
    """
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    if lead.has_website is None or lead.has_website is False:
        raise HTTPException(
            status_code=400,
            detail="Repair manifest only available for leads with a confirmed website (has_website=True)."
        )

    if not lead.assessment_findings:
        raise HTTPException(
            status_code=400,
            detail="No assessed findings to generate a repair manifest. Run Re-run Assessment first."
        )

    # Convert lead to dict for repair_manifest module
    lead_dict = {
        "id": lead.id,
        "company_name": lead.company_name,
        "website_url": lead.website_url,
        "assessment_findings": lead.assessment_findings,
    }

    valid_platforms = {"all", "wordpress", "static_site", "cloudflare", "nginx", "apache"}
    if platform not in valid_platforms:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid platform. Use one of: {', '.join(sorted(valid_platforms))}."
        )

    manifest = repair_manifest.build_repair_manifest(lead_dict, platform=platform)
    return manifest


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db)):
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    updates = payload.model_dump(exclude_unset=True)

    # A typed-in website gets cleaned up ("example.com" -> "https://example.com")
    # or refused outright — never saved as something the checks can't use.
    if updates.get("website_url"):
        cleaned = normalize_website_url(updates["website_url"])
        if cleaned is None:
            raise HTTPException(
                status_code=400,
                detail="That doesn't look like a valid website address (try example.com or https://example.com).",
            )
        updates["website_url"] = cleaned

    if "status" in updates and updates["status"] != lead.status:
        old_status = lead.status.value if hasattr(lead.status, "value") else lead.status
        _log_activity(
            db, lead_id, "status_change", f"Status changed from {old_status} to {updates['status']}"
        )
        lead.status_changed_at = datetime.utcnow()

    # --- Outcome tracking -------------------------------------------------
    # deal_outcome is a real Enum column, so an unknown string would raise a
    # database-level LookupError and surface as a 500. Validated here first
    # so the user gets a message they can act on instead.
    if "deal_outcome" in updates:
        new_outcome = updates["deal_outcome"]
        old_outcome = lead.deal_outcome.value if hasattr(lead.deal_outcome, "value") else lead.deal_outcome
        valid_outcomes = {o.value for o in DealOutcome}
        if new_outcome is None:
            if old_outcome is not None:
                _log_activity(
                    db, lead_id, "outcome_change", f"Outcome cleared (was {old_outcome})"
                )
                lead.deal_outcome_at = None
            # deal_value/currency are NOT cleared here. Clearing an outcome
            # by mistake should not silently delete a figure the user typed.
        elif new_outcome not in valid_outcomes:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown outcome {new_outcome!r}. Use one of: {', '.join(sorted(valid_outcomes))}.",
            )
        elif new_outcome != old_outcome:
            _log_activity(
                db,
                lead_id,
                "outcome_change",
                f"Outcome changed from {old_outcome or 'not recorded'} to {new_outcome}",
            )
            lead.deal_outcome_at = datetime.utcnow()

    if "deal_value" in updates:
        value = updates["deal_value"]
        if value is not None:
            if value < 0:
                raise HTTPException(
                    status_code=400,
                    detail="Deal value can't be negative.",
                )
            if value != int(value) and round(value, 2) != value:
                raise HTTPException(
                    status_code=400,
                    detail="Deal value can't have more than 2 decimal places.",
                )
        old_value = lead.deal_value
        if value != old_value:
            _log_activity(
                db,
                lead_id,
                "deal_value_change",
                f"Deal value changed from {old_value if old_value is not None else 'not set'} "
                f"to {value if value is not None else 'not set'}",
            )

    if "deal_currency" in updates:
        currency = updates["deal_currency"]
        if currency is not None:
            # Stored upper-case, which is what every ISO 4217 code is, so
            # "eur" and "EUR" are never counted as two different currencies
            # in the per-currency totals. Not validated against a currency
            # list on purpose: the user sells in 8 countries and a rigid
            # list would block a legitimate code before it could be added.
            cleaned = str(currency).strip().upper()
            if not cleaned:
                cleaned = None
            elif len(cleaned) > 3 or not cleaned.isalpha():
                raise HTTPException(
                    status_code=400,
                    detail="Use a 3-letter currency code, e.g. EUR, USD, GBP, CHF, AED, AUD.",
                )
            updates["deal_currency"] = cleaned
            old_currency = lead.deal_currency
            if cleaned != old_currency:
                _log_activity(
                    db,
                    lead_id,
                    "deal_value_change",
                    f"Deal currency changed from {old_currency or 'not set'} to {cleaned or 'not set'}",
                )

    for field, value in updates.items():
        setattr(lead, field, value)
    lead.updated_at = datetime.utcnow()
    commit_or_rollback(db, "your changes to this lead")
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}", response_model=LeadOut)
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    """Soft delete — sends the lead to Recently Deleted. Reversible via /restore."""
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.deleted_at = datetime.utcnow()
    commit_or_rollback(db, "the deletion")
    db.refresh(lead)
    return lead


@router.post("/{lead_id}/restore", response_model=LeadOut)
def restore_lead(lead_id: int, db: Session = Depends(get_db)):
    """Undo — clears deleted_at, lead reappears in the normal Leads panel."""
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.deleted_at = None
    _log_activity(db, lead_id, "restored", "Restored from Recently Deleted")
    commit_or_rollback(db, "the restore")
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}/permanent")
def permanently_delete_lead(lead_id: int, db: Session = Depends(get_db)):
    """
    Actually removes the row (and its decision-makers, via the model's
    cascade). No undo past this point — the frontend must confirm this
    explicitly before calling it.
    """
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(lead)
    commit_or_rollback(db, "the permanent deletion")
    return {"permanently_deleted": lead_id}


@router.patch("/{lead_id}/decision-makers/{dm_id}", response_model=LeadOut)
def update_decision_maker(lead_id: int, dm_id: int, payload: DecisionMakerUpdate, db: Session = Depends(get_db)):
    dm = db.query(DecisionMaker).filter(DecisionMaker.id == dm_id, DecisionMaker.lead_id == lead_id).first()
    if not dm:
        raise HTTPException(status_code=404, detail="Decision-maker not found on this lead")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(dm, field, value)
    commit_or_rollback(db, "the decision-maker details")
    lead = db.query(Lead).get(lead_id)
    return lead


@router.post("/{lead_id}/suppress", response_model=LeadOut)
def suppress_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.suppressed = True
    lead.status = LeadStatus.NOT_INTERESTED
    lead.status_changed_at = datetime.utcnow()
    for dm in lead.decision_makers:
        if dm.email:
            db.add(SuppressionEntry(email=dm.email, reason="Manually suppressed from lead detail"))
    _log_activity(db, lead_id, "suppressed", "Lead suppressed and added to do-not-contact list")
    # The suppression entries and the lead's own flag belong to the same
    # decision — never save one without the other.
    commit_or_rollback(db, "the suppression")
    db.refresh(lead)
    return lead


@router.post("/{lead_id}/draft-outreach", response_model=LeadOut)
def draft_outreach(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(Lead).get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if lead.suppressed:
        raise HTTPException(status_code=409, detail="Lead is suppressed — refusing to draft outreach.")
    if lead.has_website is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "This lead's website hasn't been checked yet, so there's nothing true to say about it. "
                "Use the search links in the Verify row: if you find a site, paste it into the Website "
                "field and click Re-run Assessment. If there really isn't one, click Confirm: no website."
            ),
        )

    app_settings = get_app_settings(db)

    first_name = None
    if lead.decision_makers and lead.decision_makers[0].name:
        first_name = lead.decision_makers[0].name.split(" ")[0]

    try:
        draft = outreach.draft_outreach_email(
            company_name=lead.company_name,
            contact_first_name=first_name,
            has_website=lead.has_website,
            assessment_issues=lead.assessment_issues,
            sender_name=app_settings.sender_name,
            sender_physical_address=app_settings.sender_physical_address,
            unsubscribe_base_url=app_settings.unsubscribe_base_url,
            website_url=lead.website_url,
        )
    except OutreachComplianceNotConfigured as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc

    lead.outreach_email_subject = draft["subject"]
    lead.outreach_email_body = draft["body"]
    _log_activity(db, lead_id, "outreach_drafted", f"Outreach draft generated: \"{draft['subject']}\"")
    commit_or_rollback(db, "the outreach draft")
    db.refresh(lead)
    return lead


async def _store_assessment(
 lead: Lead,
 db: Session,
 app_settings,
 *,
 log_prefix: str,
 run_enrichment: bool = True,
 candidate_url: str | None = None,
) -> tuple[int | None, bool | None]:
 """
 Runs the real website check and saves every result as one unit.

 Shared by single-lead Re-run Assessment and the bulk Refresh so both
 paths use exactly the same scanning, scoring and field-write code. A
 saved URL is required: assess_website(None) is the deliberate "a human
 confirmed this business has no website" path, which a bulk run must
 never take on an unchecked lead.
 """
 # A discovered URL is only written to the lead if the live check below
 # confirms it. A dead search result must not overwrite a real,
 # human-confirmed "no website" state with an unverified URL.
 target_url = candidate_url or lead.website_url
 if target_url:
  cleaned = normalize_website_url(target_url)
  if cleaned is None:
   raise ValueError("The website address isn't valid. Fix it above and try again.")
  target_url = cleaned

 assessment = await site_assessment.assess_website(
  target_url,
  pagespeed_api_key=app_settings.pagespeed_api_key,
  request_delay=app_settings.request_delay_seconds,
 )
 if candidate_url and assessment["has_website"]:
  lead.website_url = target_url
 # The score is built from Google's own category scores. The old
 # per-finding weights (score_no_website / score_low_performance /
 # score_mobile_fail / score_no_ssl) are gone: one of them depended on an
 # audit Lighthouse no longer returns, and the set of weights was a
 # preference rather than a measurement. They stay on AppSettings so no
 # stored configuration is destroyed, but nothing reads them now.
 category_scores = {
  "performance": assessment.get("performance_score"),
  "accessibility": assessment.get("accessibility_score"),
  "best-practices": assessment.get("best_practices_score"),
  "seo": assessment.get("seo_score"),
 }
 score, tier, factors, coverage = scoring.score_lead(
  has_website=assessment["has_website"],
  category_scores=category_scores,
 )

 lead.has_website = assessment["has_website"]
 lead.performance_score = assessment.get("performance_score")
 lead.accessibility_score = assessment.get("accessibility_score")
 lead.best_practices_score = assessment.get("best_practices_score")
 lead.seo_score = assessment.get("seo_score")
 lead.score_coverage = coverage
 lead.mobile_friendly = assessment.get("mobile_friendly")
 lead.has_viewport = assessment.get("has_viewport")
 lead.has_ssl = assessment.get("has_ssl")
 # Whether the page we just measured belongs to this business at all. It is
 # decided from the saved address, not the measurement, and stored beside the
 # result so the pitch list can refuse somebody else's page.
 is_own, own_reason = own_site.classify(lead.company_name, lead.website_url)
 lead.website_is_own = is_own
 lead.website_own_note = own_reason
 lead.assessment_issues = assessment.get("assessment_issues")
 lead.assessment_findings = assessment.get("assessment_findings")
 lead.assessment_tool_notes = assessment.get("assessment_tool_notes")
 lead.assessed_at = datetime.utcnow()
 # Archive the old screenshot before overwriting (for timeline feature)
 old_screenshot = lead.website_screenshot
 if old_screenshot:
     db.execute(
         text("""
         INSERT INTO screenshot_history
         (lead_id, website_screenshot, assessed_at, performance_score, has_ssl, has_viewport, mobile_friendly)
         VALUES (:lead_id, :screenshot, :assessed_at, :perf, :ssl, :viewport, :mobile)
         """),
         {
             "lead_id": lead.id,
             "screenshot": old_screenshot,
             "assessed_at": lead.assessed_at or datetime.utcnow().isoformat(),
             "perf": lead.performance_score,
             "ssl": lead.has_ssl,
             "viewport": lead.has_viewport,
             "mobile": lead.mobile_friendly,
         },
     )

 # Overwritten together with every other assessment field, so the stored
 # screenshot always belongs to the latest assessment (and is cleared if
 # this run produced none, rather than leaving a stale image behind).
 lead.website_screenshot = assessment.get("website_screenshot")
 lead.has_screenshot = bool(assessment.get("website_screenshot"))
 lead.lead_score = score
 lead.lead_score_tier = tier
 lead.score_factors = factors

 if assessment["has_website"]:
  findings_count = len(assessment.get("assessment_findings") or [])
  if score is None:
   # Nothing was measurable this run. Saying "score None" would look
   # like a bug; saying "scored 0" would be a false claim.
   offline = any(
    f.get("id") == "site_offline" for f in (assessment.get("assessment_findings") or [])
   )
   _log_activity(
    db, lead.id, "reassessed",
    (
     f"{log_prefix} — the website does not load, so nothing else could be measured"
     if offline
     else f"{log_prefix} — website confirmed, but Google returned no scores so it is not scored"
    ),
   )
  else:
   _log_activity(
    db, lead.id, "reassessed",
    f"{log_prefix} — priority score {score} ({tier}), "
    f"{findings_count} finding{'s' if findings_count != 1 else ''}, "
    f"{coverage} of 4 categories measured",
   )
 else:
  _log_activity(db, lead.id, "reassessed", f"{log_prefix} — confirmed no website")

 # Hunter enrichment is deliberately NOT part of a bulk website refresh:
 # the user approved re-checking websites only, and a 200-lead run would
 # burn Hunter quota for no new finding. Single-lead reassess keeps it.
 if run_enrichment:
  # LocationIQ never gave us a domain to search at discovery time, so
  # Hunter enrichment never got a chance to run then. Now that a real
  # website_url may finally be known, give it a real shot here — but
  # only if no decision-maker email is already on file, so this never
  # overwrites something you've already filled in by hand.
  existing_email = any(dm.email for dm in lead.decision_makers)
  if lead.website_url and not existing_email:
   try:
    found_emails = await enrichment.find_company_emails(
     lead.website_url,
     hunter_api_key=app_settings.hunter_api_key,
     request_delay=app_settings.request_delay_seconds,
    )
   except EnrichmentNotConfigured:
    found_emails = []
   except EnrichmentFailed as exc:
    # The assessment itself succeeded — only the email lookup didn't.
    # It is recorded on the lead's timeline so the user can tell "no
    # email found" from "the lookup failed", instead of the failure
    # vanishing. The note is a tool note, filtered out of outreach.
    found_emails = []
    _log_activity(db, lead.id, "enrichment_failed", f"Email lookup failed — {exc}")
   if found_emails:
    best = found_emails[0]
    target_dm = lead.decision_makers[0] if lead.decision_makers else DecisionMaker(lead_id=lead.id)
    target_dm.email = best["email"]
    target_dm.email_verified = best["verified"]
    if best.get("first_name") or best.get("last_name"):
     target_dm.name = f"{best.get('first_name', '')} {best.get('last_name', '')}".strip()
    if best.get("position"):
     target_dm.title = best["position"]
    if target_dm not in lead.decision_makers:
     lead.decision_makers.append(target_dm)

 # The whole assessment is saved as one unit. If any of it fails to write,
 # the lead keeps the results of its previous check rather than ending up
 # with a new score next to an old screenshot and an old issue list.
 commit_or_rollback(db, "this assessment")
 db.refresh(lead)
 return score, lead.has_website


@router.post("/{lead_id}/reassess", response_model=LeadOut)
async def reassess_lead(lead_id: int, db: Session = Depends(get_db)):
 """
 Runs a REAL website check against lead.website_url as it currently
 stands, and scores accordingly. This is the only path that ever sets
 has_website to True or False (a confirmed state) for a LocationIQ lead —
 discovery itself leaves it as None ("not checked") since LocationIQ
 doesn't report websites at all.

 Calling this with website_url left blank IS the deliberate "confirm
 this business genuinely has no website" action — assess_website(None)
 correctly returns has_website=False for that case, which is now a real
 human confirmation, not an automatic guess.
 """
 lead = db.query(Lead).get(lead_id)
 if not lead:
  raise HTTPException(status_code=404, detail="Lead not found")

 app_settings = get_app_settings(db)
 try:
  await _store_assessment(lead, db, app_settings, log_prefix="Reassessed")
 except ValueError as exc:
  raise HTTPException(status_code=400, detail=str(exc)) from exc
 return lead


# A full refresh makes hundreds of real external calls and can run for a
# long time. This lock stops a double-click starting a second run against
# the same database while the first one is still writing.
_refresh_lock = asyncio.Lock()
_refresh_cancel_requested = False
_refresh_progress = {
    "running": False,
    "done": False,
    "cancelled": False,
    "total": 0,
    "processed": 0,
    "refreshed": 0,
    "discovered": 0,
    "failed": 0,
    "skipped": 0,
    "current": None,
    "error": None,
    "started_at": None,
}

# Test seam: the standalone test records sleeps instead of really waiting.
_sleep = asyncio.sleep


def _short_error(exc: Exception, limit: int = 240) -> str:
 """One readable line from an exception or an HTTPException's detail."""
 raw = str(getattr(exc, "detail", "") or exc)
 text = " ".join(raw.split())
 return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


async def _refresh_one_lead(
 lead: Lead, db: Session, app_settings, *, discover_missing: bool = False
 ) -> dict:
 """Re-check one lead; one bad lead must not stop the rest of the batch."""
 candidate = None
 if not (lead.website_url or "").strip():
  # assess_website(None) means "a human confirmed there is no website".
  # Never take that path in a bulk run. With discover_missing the tool first
  # searches the open web for a real URL; a search hit alone is not proof.
  if not discover_missing:
   return {
    "lead_id": lead.id,
    "company_name": lead.company_name,
    "status": "skipped",
    "reason": "No saved website address — skipped so a blank URL is never "
    "treated as a confirmed no-website result.",
   }
  try:
   candidate = await website_lookup.find_website(
    lead.company_name,
    lead.city,
    lead.country,
    getattr(app_settings, "brave_search_api_key", None),
   )
  except SearchNotConfigured as exc:
   return {
    "lead_id": lead.id,
    "company_name": lead.company_name,
    "status": "skipped",
    "reason": str(exc),
   }
  except SearchFailed as exc:
   return {
    "lead_id": lead.id,
    "company_name": lead.company_name,
    "status": "failed",
    "error": f"Website lookup failed: {_short_error(exc)}",
   }
  if not candidate:
   return {
    "lead_id": lead.id,
    "company_name": lead.company_name,
    "status": "skipped",
    "reason": "Web search found no matching website for this business — "
    "its confirmed no-website state was left untouched.",
   }
 try:
  score, has_website = await _store_assessment(
   lead, db, app_settings,
   log_prefix=(
    "Refresh-all found website" if candidate
    else "Refresh-all reassessed"
   ),
   run_enrichment=False,
   candidate_url=candidate,
  )
 except HTTPException:
  # A failed save is a database problem for the whole batch, not one
  # lead's bad website. Let it surface as a readable 500.
  raise
 except Exception as exc:
  # Discard this lead's half-written field changes before logging the
  # failure, or they could ride along in somebody else's later commit.
  db.rollback()
  error = _short_error(exc)
  try:
   _log_activity(
    db, lead.id, "reassessed",
    f"Refresh-all reassessed — website check failed: {error}",
   )
   commit_or_rollback(db, "the refresh failure note")
  except Exception:
   # A database that cannot even save the note must not stop the batch;
   # commit_or_rollback has already rolled the session back.
   pass
  return {
   "lead_id": lead.id,
   "company_name": lead.company_name,
   "status": "failed",
   "error": error,
  }
 if candidate and has_website is not True:
  return {
   "lead_id": lead.id,
   "company_name": lead.company_name,
   "status": "failed",
   "error": "Search found a candidate site, but the live check did not confirm it; "
   "no unverified URL was saved.",
  }
 return {
  "lead_id": lead.id,
  "company_name": lead.company_name,
  "status": "discovered" if candidate else "refreshed",
  "website_url": candidate,
  "score": score,
  "has_website": has_website,
 }

def _reset_refresh_progress():
 _refresh_progress.update({
  "running": False, "done": False, "cancelled": False, "total": 0, "processed": 0,
  "refreshed": 0, "discovered": 0, "failed": 0, "skipped": 0,
  "current": None, "error": None, "started_at": None,
 })


def _update_refresh_counts(results: list[dict]):
 _refresh_progress["processed"] = len(results)
 _refresh_progress["refreshed"] = sum(r["status"] in ("refreshed", "discovered") for r in results)
 _refresh_progress["discovered"] = sum(r["status"] == "discovered" for r in results)
 _refresh_progress["failed"] = sum(r["status"] == "failed" for r in results)
 _refresh_progress["skipped"] = sum(r["status"] == "skipped" for r in results)


@router.get("/refresh-all/progress")
def get_refresh_progress():
 """Progress for the current or most recent refresh run (polled by the UI)."""
 return dict(_refresh_progress)


@router.post("/refresh-all/cancel")
def cancel_refresh_all():
 """Request the running refresh to stop after the current lead finishes."""
 global _refresh_cancel_requested
 if not _refresh_progress.get("running"):
  return {"ok": True, "running": False, "message": "No refresh is running."}
 _refresh_cancel_requested = True
 return {"ok": True, "running": True, "message": "Cancellation requested. The refresh will stop after the current lead."}


@router.post("/refresh-all")
async def refresh_all_leads(
 issue: str | None = None,
 country: str | None = None,
 industry: str | None = None,
 status: str | None = None,
 discover_missing: bool = False,
 db: Session = Depends(get_db),
):
 """
 Re-run the real website assessment on existing leads, in id order.
 Useful after the scanning logic has changed — this confirms whether
 previous findings are still true. Soft-deleted leads are never touched.

 `issue`, `country`, `industry` and `status` accept the same filters as the
 Ledger, so a refresh follows the view the user is looking at and a full run
 can be split into smaller batches. Leads with no saved URL are skipped
 unless `discover_missing` is set, which searches the open web for a real
 candidate and only saves it after the normal website check confirms it. No
 URL is ever guessed.

 Each lead is saved on its own, so one failure cannot roll back earlier
 results. The configured delay is observed between attempted leads.
 """
 if _refresh_lock.locked():
  raise HTTPException(
   status_code=409,
   detail="A website refresh is already running. Wait for it to finish before starting another.",
  )
 await _refresh_lock.acquire()
 try:
  app_settings = get_app_settings(db)
  query = db.query(Lead).filter(Lead.deleted_at.is_(None))
  if country:
   query = query.filter(Lead.country == country.upper())
  if industry:
   query = query.filter(func.lower(Lead.industry) == industry.lower())
  if status:
   try:
    status_enum = LeadStatus(status)
   except ValueError as exc:
    raise HTTPException(status_code=400, detail=f"Invalid status: {status}") from exc
   query = query.filter(Lead.status == status_enum)
  if issue:
   query = apply_issue_filter(query, issue, db, allow_followup=False)

  leads = query.order_by(Lead.id.asc()).all()
  delay = max(0.0, float(app_settings.request_delay_seconds or 0))
  has_search_key = bool(getattr(app_settings, "brave_search_api_key", None))
  attempted_total = sum(
   1 for lead in leads
   if (lead.website_url or "").strip() or (discover_missing and has_search_key)
  )
  global _refresh_cancel_requested
  _refresh_cancel_requested = False
  _reset_refresh_progress()
  _refresh_progress.update({
   "running": True, "done": False, "cancelled": False, "total": len(leads), "started_at": time.time(),
  })
  attempted = 0

  results: list[dict] = []
  cancelled = False
  try:
   for lead in leads:
    if _refresh_cancel_requested:
     cancelled = True
     _refresh_progress["cancelled"] = True
     break
    _refresh_progress["current"] = lead.company_name
    result = await _refresh_one_lead(
     lead, db, app_settings, discover_missing=discover_missing
    )
    results.append(result)
    _update_refresh_counts(results)
    # A no-website lead with the lookup enabled still makes a real Brave call
    # even when the answer is "no match" (reported as skipped). Count it,
    # but only sleep between calls and never after the final one.
    makes_call = bool((lead.website_url or "").strip()) or (
     discover_missing and has_search_key
    )
    if makes_call:
     attempted += 1
     if attempted < attempted_total:
      await _sleep(delay)
    if _refresh_cancel_requested:
     cancelled = True
     _refresh_progress["cancelled"] = True
     break
  except Exception as exc:
   _refresh_progress["error"] = _short_error(exc)
   raise
  finally:
   _refresh_progress["running"] = False
   _refresh_progress["done"] = True
   _refresh_progress["current"] = None
   _refresh_progress["cancelled"] = cancelled

  # A re-check only rewrites what the live scan actually measured, so a lead
  # can legitimately stay in the filter it was launched from (the site really
  # still has no SSL, still fails on mobile, and so on). Counting what is left
  # after the run lets the UI report how much the batch really cleared instead
  # of implying the filtered list must empty out.
  remaining = len(leads)
  if issue:
   db.expire_all()
   remaining_query = db.query(Lead).filter(Lead.deleted_at.is_(None))
   if country:
    remaining_query = remaining_query.filter(Lead.country == country.upper())
   if industry:
    remaining_query = remaining_query.filter(func.lower(Lead.industry) == industry.lower())
   if status:
    remaining_query = remaining_query.filter(Lead.status == LeadStatus(status))
   remaining_query = apply_issue_filter(remaining_query, issue, db, allow_followup=False)
   remaining = remaining_query.count()

  return {
   "total": len(leads),
   "refreshed": sum(r["status"] in ("refreshed", "discovered") for r in results),
   "discovered": sum(r["status"] == "discovered" for r in results),
   "failed": sum(r["status"] == "failed" for r in results),
   "skipped": sum(r["status"] == "skipped" for r in results),
   "remaining": remaining,
   "cleared": max(0, len(leads) - remaining),
   "cancelled": cancelled,
   "results": results,
  }
 finally:
  _refresh_lock.release()


@router.post("/discover", response_model=list[LeadOut])
async def discover_leads(payload: DiscoverRequest, db: Session = Depends(get_db)):
    app_settings = get_app_settings(db)

    try:
        raw_results = await discovery.discover_businesses(
            industry=payload.industry,
            city=payload.city,
            country=payload.country,
            api_key=app_settings.locationiq_api_key,
            request_delay=app_settings.request_delay_seconds,
            max_results=payload.max_results,
        )
    except DiscoveryNotConfigured as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc
    except DiscoveryRequestFailed as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    created: list[Lead] = []
    for item in raw_results:
        existing = None
        if item.get("google_place_id"):
            # Deliberately NOT filtering out soft-deleted leads here: if you
            # deleted a business and rescan, you don't want it silently
            # re-added, and the unique constraint on google_place_id would
            # reject the duplicate insert anyway. A soft-deleted lead still
            # counts as "already seen" for discovery purposes.
            existing = db.query(Lead).filter(Lead.google_place_id == item["google_place_id"]).first()
        if existing:
            continue

        # LocationIQ's Nearby search itself never reports a website, but the
        # Lookup enrichment pass (see modules/discovery.py) sometimes finds
        # a real one via OpenStreetMap's extratags. When it does, that's
        # genuine confirmed data — run the real assessment immediately,
        # same as a manual Re-run Assessment would. When it doesn't,
        # has_website stays honestly None ("not yet checked") rather than
        # defaulting to False, which would falsely claim confirmed absence.
        discovered_website = item.get("website_url")
        if discovered_website:
            assessment = await site_assessment.assess_website(
                discovered_website,
                pagespeed_api_key=app_settings.pagespeed_api_key,
                request_delay=app_settings.request_delay_seconds,
            )
            score, tier, factors, coverage = scoring.score_lead(
                has_website=assessment["has_website"],
                category_scores={
                    "performance": assessment.get("performance_score"),
                    "accessibility": assessment.get("accessibility_score"),
                    "best-practices": assessment.get("best_practices_score"),
                    "seo": assessment.get("seo_score"),
                },
            )
            lead = Lead(
                company_name=item["company_name"],
                industry=item.get("industry"),
                country=item["country"],
                city=item.get("city"),
                address=item.get("address"),
                phone=item.get("phone"),
                website_url=discovered_website,
                social_profiles=item.get("social_profiles") or {},
                google_place_id=item.get("google_place_id"),
                has_website=assessment["has_website"],
                performance_score=assessment.get("performance_score"),
                accessibility_score=assessment.get("accessibility_score"),
                best_practices_score=assessment.get("best_practices_score"),
                seo_score=assessment.get("seo_score"),
                score_coverage=coverage,
                mobile_friendly=assessment.get("mobile_friendly"),
                has_viewport=assessment.get("has_viewport"),
                has_ssl=assessment.get("has_ssl"),
                assessment_issues=assessment.get("assessment_issues"),
                assessment_findings=assessment.get("assessment_findings"),
                assessment_tool_notes=assessment.get("assessment_tool_notes"),
                assessed_at=datetime.utcnow(),
                website_screenshot=assessment.get("website_screenshot"),
                has_screenshot=bool(assessment.get("website_screenshot")),
                lead_score=score,
                lead_score_tier=tier,
                score_factors=factors,
                status=LeadStatus.NEW,
            )
        else:
            # LocationIQ doesn't report websites for all discovered businesses.
            # Instead of waiting for manual verification, proactively search
            # for a website using Brave Search (if configured).
            discovered_website = None
            website_search_attempted = False
            if app_settings.brave_search_api_key:
                try:
                    discovered_website = await website_lookup.find_website(
                        item["company_name"],
                        item.get("city"),
                        item.get("country"),
                        app_settings.brave_search_api_key,
                    )
                    website_search_attempted = True
                    await asyncio.sleep(app_settings.request_delay_seconds)
                except website_lookup.SearchNotConfigured:
                    pass
                except website_lookup.SearchFailed as exc:
                    # Log the search failure but don't block - try assessment anyway
                    pass

            if discovered_website:
                # Found a potential website - assess it
                assessment = await site_assessment.assess_website(
                    discovered_website,
                    pagespeed_api_key=app_settings.pagespeed_api_key,
                    request_delay=app_settings.request_delay_seconds,
                )
                score, tier, factors, coverage = scoring.score_lead(
                    has_website=assessment["has_website"],
                    category_scores={
                        "performance": assessment.get("performance_score"),
                        "accessibility": assessment.get("accessibility_score"),
                        "best-practices": assessment.get("best_practices_score"),
                        "seo": assessment.get("seo_score"),
                    },
                )
                lead = Lead(
                    company_name=item["company_name"],
                    industry=item.get("industry"),
                    country=item["country"],
                    city=item.get("city"),
                    address=item.get("address"),
                    phone=item.get("phone"),
                    website_url=discovered_website,
                    social_profiles=item.get("social_profiles") or {},
                    google_place_id=item.get("google_place_id"),
                    has_website=assessment["has_website"],
                    performance_score=assessment.get("performance_score"),
                    accessibility_score=assessment.get("accessibility_score"),
                    best_practices_score=assessment.get("best_practices_score"),
                    seo_score=assessment.get("seo_score"),
                    score_coverage=coverage,
                    mobile_friendly=assessment.get("mobile_friendly"),
                    has_viewport=assessment.get("has_viewport"),
                    has_ssl=assessment.get("has_ssl"),
                    assessment_issues=assessment.get("assessment_issues"),
                    assessment_findings=assessment.get("assessment_findings"),
                    assessment_tool_notes=assessment.get("assessment_tool_notes"),
                    assessed_at=datetime.utcnow(),
                    website_screenshot=assessment.get("website_screenshot"),
                    has_screenshot=bool(assessment.get("website_screenshot")),
                    lead_score=score,
                    lead_score_tier=tier,
                    score_factors=factors,
                    status=LeadStatus.NEW,
                )
                # Calculate responsiveness score
                lead.responsiveness_score = business_responsiveness.score_business_responsiveness(
                    phone=item.get("phone"),
                    website_url=discovered_website,
                    social_profiles=item.get("social_profiles") or {},
                    has_website=assessment["has_website"],
                    assessment_issues=assessment.get("assessment_issues"),
                    industry=item.get("industry"),
                )
                lead.responsiveness_tier = business_responsiveness.get_responsiveness_tier(lead.responsiveness_score)
            else:
                # Could not find a website - create lead without one
                # These are your HIGHEST PRIORITY targets: businesses that need a website
                lead = Lead(
                    company_name=item["company_name"],
                    industry=item.get("industry"),
                    country=item["country"],
                    city=item.get("city"),
                    address=item.get("address"),
                    phone=item.get("phone"),
                    website_url=None,
                    social_profiles=item.get("social_profiles") or {},
                    google_place_id=item.get("google_place_id"),
                    has_website=None,
                    performance_score=None,
                    mobile_friendly=None,
                    has_ssl=None,
                    assessment_issues=[
                        "Website not yet checked — attempting to discover via search.",
                        "Use the Verify row to find the real URL, or click 'Confirm: no website' if none exists."
                    ],
                    assessed_at=None,
                    lead_score=None,
                    lead_score_tier=None,
                    score_factors=None,
                    status=LeadStatus.NEW,
                )
                # Calculate responsiveness score for leads without websites
                lead.responsiveness_score = business_responsiveness.score_business_responsiveness(
                    phone=item.get("phone"),
                    website_url=None,
                    social_profiles=item.get("social_profiles") or {},
                    has_website=None,  # Not checked yet
                    assessment_issues=["Website not yet checked - attempting to discover via search."],
                    industry=item.get("industry"),
                )
                lead.responsiveness_tier = business_responsiveness.get_responsiveness_tier(lead.responsiveness_score)

        dm = DecisionMaker(linkedin_search_url=enrichment.linkedin_search_url(item["company_name"]))
        lead.decision_makers.append(dm)

        # Persist the lead row before any Hunter activity log so lead.id exists.
        db.add(lead)
        db.flush()

        try:
            found_emails = await enrichment.find_company_emails(
                item.get("website_url"),
                hunter_api_key=app_settings.hunter_api_key,
                request_delay=app_settings.request_delay_seconds,
            )
        except EnrichmentNotConfigured:
            found_emails = []
        except EnrichmentFailed as exc:
            # One failed lookup must not sink a whole scan — the business is
            # still a real lead worth keeping. The reason is kept on the lead
            # rather than discarded, so "no email found" never silently means
            # "Hunter was never actually asked".
            found_emails = []
            _log_activity(db, lead.id, "enrichment_failed", f"Email lookup failed — {exc}")
        if found_emails:
            best = found_emails[0]
            dm.email = best["email"]
            dm.email_verified = best["verified"]
            if best.get("first_name") or best.get("last_name"):
                dm.name = f"{best.get('first_name', '')} {best.get('last_name', '')}".strip()
            if best.get("position"):
                dm.title = best["position"]

        created.append(lead)

    # One commit for every new lead in this scan: a failure saves none of
    # them, and because a missing business is only ever treated as "already
    # seen" once it is in the database, the next scan simply finds them again.
    # Costs nothing but the API retry; nothing is duplicated.
    commit_or_rollback(db, f"the {len(created)} new lead(s) from this scan")
    for lead in created:
        db.refresh(lead)
    return created