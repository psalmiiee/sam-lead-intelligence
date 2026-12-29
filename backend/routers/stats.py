"""
Every number here is a real COUNT() against the database — no estimates,
no invented trends, no metrics the app doesn't actually track.

Post-LocationIQ-switch note: has_website is now a genuine three-state field
(True / False / None-not-checked), and lead_score_tier is None for any lead
that hasn't been assessed yet. Both are handled explicitly below so a
"not yet checked" lead is never silently counted as "confirmed no website"
or quietly dropped from the tier breakdown.

Soft-deleted leads (Lead.deleted_at is set — i.e. sitting in Recently
Deleted) are excluded from EVERY count below via `active`. A lead you've
deleted should not keep inflating your totals while it's out of the
Leads panel.
"""
import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from db.config_service import get_app_settings
from db.database import get_db
from db.models import DealOutcome, Lead, LeadScoreTier, LeadStatus
from modules.deal_value import outcome_counts, summarise_deal_values
from schemas import StatsOut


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

router = APIRouter(prefix="/api/stats", tags=["stats"])

FIXED_INDUSTRIES = [
    "retail",
    "professional services",
    "hospitality",
    "healthcare",
    "automotive",
    "construction & home services",
    "beauty & wellness",
    "fitness & recreation",
    "real estate",
    "food & beverage",
    "pet services",
    "financial services",
    "education & training",
]


@router.get("", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
    active = Lead.deleted_at.is_(None)

    total_leads = db.query(func.count(Lead.id)).filter(active).scalar() or 0
    suppressed_count = db.query(func.count(Lead.id)).filter(active, Lead.suppressed.is_(True)).scalar() or 0
    outreach_drafts_count = (
        db.query(func.count(Lead.id)).filter(active, Lead.outreach_email_body.isnot(None)).scalar() or 0
    )

    # "Not Scored" is a real, honest 4th bucket — not a tier, but it keeps
    # this breakdown's total matching total_leads instead of silently
    # under-counting every not-yet-assessed lead.
    by_tier = {tier.value: 0 for tier in LeadScoreTier}
    by_tier["Not Scored"] = 0
    for tier, count in (
        db.query(Lead.lead_score_tier, func.count(Lead.id)).filter(active).group_by(Lead.lead_score_tier)
    ):
        if tier is None:
            by_tier["Not Scored"] += count
        else:
            by_tier[tier.value if hasattr(tier, "value") else tier] = count

    by_status = {status.value: 0 for status in LeadStatus}
    for status, count in db.query(Lead.status, func.count(Lead.id)).filter(active).group_by(Lead.status):
        if status is not None:
            by_status[status.value if hasattr(status, "value") else status] = count

    by_country = {"US": 0, "NL": 0, "GB": 0, "CA": 0, "DE": 0, "CH": 0, "AU": 0, "AE": 0}
    for country, count in db.query(Lead.country, func.count(Lead.id)).filter(active).group_by(Lead.country):
        by_country[country] = by_country.get(country, 0) + count

    by_industry = {cat: 0 for cat in FIXED_INDUSTRIES}
    by_industry["Other"] = 0
    for industry, count in db.query(Lead.industry, func.count(Lead.id)).filter(active).group_by(Lead.industry):
        key = industry if industry in FIXED_INDUSTRIES else "Other"
        by_industry[key] += count

    # IMPORTANT: these count CONFIRMED findings only (has_website/has_ssl/
    # mobile_friendly === False), never leads that simply haven't been
    # checked yet (=== None). A not-yet-checked lead must never inflate
    # these counts — that would be exactly the false claim this whole
    # three-state model exists to prevent.
    issue_not_checked = (
        db.query(func.count(Lead.id)).filter(active, Lead.has_website.is_(None)).scalar() or 0
    )
    issue_no_website = (
        db.query(func.count(Lead.id)).filter(active, Lead.has_website.is_(False)).scalar() or 0
    )
    issue_no_ssl = db.query(func.count(Lead.id)).filter(active, Lead.has_ssl.is_(False)).scalar() or 0
    issue_mobile_fail = (
        db.query(func.count(Lead.id)).filter(active, Lead.mobile_friendly.is_(False)).scalar() or 0
    )
    issue_low_performance = (
        db.query(func.count(Lead.id))
        .filter(active, Lead.performance_score.isnot(None), Lead.performance_score < 50)
        .scalar()
        or 0
    )

    # Counts derived from stored findings / tool notes (same meanings as the Ledger issue filters).
    issue_no_viewport = issue_page_error = issue_js_errors = 0
    issue_site_offline = 0
    issue_slow_lcp = issue_layout_shift = issue_blocking_time = 0
    issue_accessibility = issue_seo = issue_page_errors = 0
    issue_partly_unchecked = 0
    finding_rows = db.query(Lead.assessment_findings, Lead.assessment_tool_notes).filter(active).all()
    for findings_raw, notes_raw in finding_rows:
        if _json_list(notes_raw):
            issue_partly_unchecked += 1
        seen_ids = set()
        seen_cats = set()
        for f in _json_list(findings_raw):
            if not isinstance(f, dict):
                continue
            fid = f.get("id")
            cat = f.get("category")
            if fid:
                seen_ids.add(fid)
            if cat:
                seen_cats.add(cat)
        if "no_viewport" in seen_ids:
            issue_no_viewport += 1
        if "page_error" in seen_ids:
            issue_page_error += 1
        if "site_offline" in seen_ids:
            issue_site_offline += 1
        if "js_errors" in seen_ids:
            issue_js_errors += 1
        if "slow_lcp" in seen_ids:
            issue_slow_lcp += 1
        if "layout_shift" in seen_ids:
            issue_layout_shift += 1
        if "blocking_time" in seen_ids:
            issue_blocking_time += 1
        if "accessibility" in seen_cats:
            issue_accessibility += 1
        if "seo" in seen_cats:
            issue_seo += 1
        if "error" in seen_cats:
            issue_page_errors += 1

    app_settings = get_app_settings(db)
    followup_cutoff = datetime.utcnow() - timedelta(days=app_settings.follow_up_reminder_days)
    needs_followup_count = (
        db.query(func.count(Lead.id))
        .filter(active, Lead.status == "Contacted", Lead.status_changed_at < followup_cutoff)
        .scalar()
        or 0
    )

    # --- Outcome tracking -------------------------------------------------
    # Counted per outcome, with None surfaced as its own "No Outcome" bucket
    # rather than hidden — most leads genuinely have no outcome yet, and a
    # breakdown whose parts don't add up to the total is a lie by omission.
    raw_outcome_counts = dict(
        db.query(Lead.deal_outcome, func.count(Lead.id)).filter(active).group_by(Lead.deal_outcome)
    )
    by_outcome = outcome_counts(raw_outcome_counts)
    won_count = by_outcome.get("Won", 0)
    lost_count = by_outcome.get("Lost", 0)
    decided = won_count + lost_count
    # Win rate over DECIDED leads only. A pipeline full of "Contacted, no
    # reply yet" must not drag this down — that would make the number look
    # like a performance measure when it is really just a measure of how
    # many people haven't answered. None when nothing is decided yet, which
    # is honestly different from a 0% win rate.
    win_rate = round((won_count / decided) * 100, 1) if decided else None

    # Only WON deals count toward value. A lost deal is worth nothing, and
    # including one would overstate revenue from a figure the user typed as
    # "what it would have been worth".
    won_rows = (
        db.query(Lead.deal_currency, Lead.deal_value)
        .filter(active, Lead.deal_outcome == DealOutcome.WON)
        .all()
    )
    won_value_by_currency, won_value_count = summarise_deal_values(won_rows)
    # Real, useful information: how many won deals have no figure attached
    # yet. The UI says so rather than letting an incomplete total look final.
    won_without_value = max(0, won_count - won_value_count)

    # Score ranges + coverage period (assessed leads only).
    ls = db.query(func.min(Lead.lead_score), func.max(Lead.lead_score)).filter(active, Lead.lead_score.isnot(None)).first()
    lead_score_min, lead_score_max = (ls[0], ls[1]) if ls else (None, None)
    ps = db.query(func.min(Lead.performance_score), func.max(Lead.performance_score)).filter(active, Lead.performance_score.isnot(None)).first()
    performance_score_min, performance_score_max = (ps[0], ps[1]) if ps else (None, None)
    cov = db.query(func.min(Lead.assessed_at), func.max(Lead.assessed_at)).filter(active, Lead.assessed_at.isnot(None)).first()
    assessed_first = cov[0].isoformat() if cov and cov[0] else None
    assessed_last = cov[1].isoformat() if cov and cov[1] else None

    return StatsOut(
        total_leads=total_leads,
        suppressed_count=suppressed_count,
        outreach_drafts_count=outreach_drafts_count,
        by_tier=by_tier,
        by_status=by_status,
        by_country=by_country,
        by_industry=by_industry,
        issue_not_checked=issue_not_checked,
        issue_no_website=issue_no_website,
        issue_no_ssl=issue_no_ssl,
        issue_mobile_fail=issue_mobile_fail,
        issue_no_viewport=issue_no_viewport,
        issue_page_error=issue_page_error,
        issue_site_offline=issue_site_offline,
        issue_js_errors=issue_js_errors,
        issue_page_errors=issue_page_errors,
        issue_low_performance=issue_low_performance,
        issue_slow_lcp=issue_slow_lcp,
        issue_layout_shift=issue_layout_shift,
        issue_blocking_time=issue_blocking_time,
        issue_accessibility=issue_accessibility,
        issue_seo=issue_seo,
        issue_partly_unchecked=issue_partly_unchecked,
        needs_followup_count=needs_followup_count,
        by_outcome=by_outcome,
        win_rate=win_rate,
        won_value_by_currency=won_value_by_currency,
        won_without_value=won_without_value,
        lead_score_min=lead_score_min,
        lead_score_max=lead_score_max,
        performance_score_min=performance_score_min,
        performance_score_max=performance_score_max,
        assessed_first=assessed_first,
        assessed_last=assessed_last,
    )
