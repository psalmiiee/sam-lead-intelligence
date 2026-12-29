from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DecisionMakerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str | None
    title: str | None
    email: str | None
    email_verified: bool
    linkedin_search_url: str | None


class DecisionMakerUpdate(BaseModel):
    name: str | None = None
    title: str | None = None
    email: str | None = None
    email_verified: bool | None = None


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_name: str
    industry: str | None
    country: str
    city: str | None
    state_or_province: str | None
    address: str | None
    phone: str | None
    website_url: str | None
    has_website: bool | None
    performance_score: int | None
    accessibility_score: int | None
    best_practices_score: int | None
    seo_score: int | None
    score_coverage: int | None
    mobile_friendly: bool | None
    has_viewport: bool | None
    has_ssl: bool | None
    website_is_own: bool | None
    website_own_note: str | None
    assessment_issues: list[str] | None
    assessment_findings: list[dict] | None
    assessment_tool_notes: list[str] | None
    assessed_at: datetime | None
    has_screenshot: bool
    social_profiles: dict | None
    lead_score: int | None
    lead_score_tier: str | None
    score_factors: list[dict] | None
    outreach_email_subject: str | None
    outreach_email_body: str | None
    notes: str | None
    status: str
    status_changed_at: datetime | None
    suppressed: bool
    deal_outcome: str | None
    deal_outcome_at: datetime | None
    deal_value: float | None
    deal_currency: str | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    decision_makers: list[DecisionMakerOut] = []


class LeadUpdate(BaseModel):

    responsiveness_score: int | None
    responsiveness_tier: str | None
    status: str | None = None
    outreach_email_subject: str | None = None
    outreach_email_body: str | None = None
    website_url: str | None = None
    notes: str | None = None
    # Outcome tracking. Sent explicitly as null to CLEAR a value, so the
    # router uses exclude_unset=True and treats a present-but-null as a
    # real instruction — same pattern already used for website_url.
    deal_outcome: str | None = None
    deal_value: float | None = None
    deal_currency: str | None = None


class DiscoverRequest(BaseModel):
    industry: str
    city: str
    country: str
    max_results: int = 20


class BulkLeadIds(BaseModel):
    lead_ids: list[int]


class BulkStatusUpdate(BaseModel):
    lead_ids: list[int]
    status: str


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_type: str
    description: str
    created_at: datetime


class ConfigOut(BaseModel):
    # API keys are masked — never returned in full, ever.
    locationiq_key_masked: str | None
    pagespeed_key_masked: str | None
    hunter_key_masked: str | None
    brave_search_key_masked: str | None
    locationiq_configured: bool
    pagespeed_configured: bool
    hunter_configured: bool
    brave_search_configured: bool

    sender_name: str | None
    business_name: str | None
    sender_physical_address: str | None
    unsubscribe_base_url: str | None
    contact_email: str | None
    outreach_compliance_configured: bool

    request_delay_seconds: float
    target_countries: list[str]
    target_industries: list[str]
    follow_up_reminder_days: int

    score_no_website: int
    score_low_performance: int
    score_mobile_fail: int
    score_no_ssl: int

    updated_at: datetime | None


class ConfigUpdate(BaseModel):
    # Only present fields are changed. An empty string for a key field is
    # ignored (use this to update everything else without touching keys).
    locationiq_api_key: str | None = None
    pagespeed_api_key: str | None = None
    hunter_api_key: str | None = None
    brave_search_api_key: str | None = None

    sender_name: str | None = None
    business_name: str | None = None
    sender_physical_address: str | None = None
    unsubscribe_base_url: str | None = None
    contact_email: str | None = None
    follow_up_reminder_days: int | None = None

    request_delay_seconds: float | None = None
    target_countries: list[str] | None = None
    target_industries: list[str] | None = None

    score_no_website: int | None = None
    score_low_performance: int | None = None
    score_mobile_fail: int | None = None
    score_no_ssl: int | None = None


class StatsOut(BaseModel):
    total_leads: int
    suppressed_count: int
    outreach_drafts_count: int

    by_tier: dict[str, int]  # "High" | "Medium" | "Low" -> count
    by_status: dict[str, int]  # "New" | "Contacted" | ... -> count
    by_country: dict[str, int]  # "US" | "NL" -> count
    by_industry: dict[str, int]  # the 5 fixed categories, plus "Other" for anything else

    issue_no_website: int
    issue_no_ssl: int
    issue_mobile_fail: int
    issue_low_performance: int
    issue_not_checked: int = 0
    issue_no_viewport: int = 0
    issue_page_error: int = 0
    issue_site_offline: int = 0
    issue_js_errors: int = 0
    issue_page_errors: int = 0
    issue_slow_lcp: int = 0
    issue_layout_shift: int = 0
    issue_blocking_time: int = 0
    issue_accessibility: int = 0
    issue_seo: int = 0
    issue_partly_unchecked: int = 0
    needs_followup_count: int

    # Outcome tracking. Every key is always present: "Won", "Lost",
    # "No Reply" and "No Outcome" (leads with nothing recorded yet).
    by_outcome: dict[str, int]
    # Won ÷ (Won + Lost), as a percentage. None when nothing is decided yet
    # — deliberately not 0, because "no data" and "never won" differ.
    win_rate: float | None
    # Per currency, never combined. No conversion exists in this app.
    won_value_by_currency: dict[str, float]
    # Won deals with no figure entered yet, so an incomplete total is
    # labeled as incomplete rather than looking finished.
    won_without_value: int

    # Score ranges (min/max over assessed leads). None when no assessed leads.
    lead_score_min: int | None = None
    lead_score_max: int | None = None
    performance_score_min: int | None = None
    performance_score_max: int | None = None
    # Coverage period: earliest and latest assessed_at among assessed leads.
    assessed_first: str | None = None
    assessed_last: str | None = None
