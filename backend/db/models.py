import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import deferred, relationship

from db.database import Base


class LeadStatus(str, enum.Enum):
    NEW = "New"
    CONTACTED = "Contacted"
    RESPONDED = "Responded"
    NOT_INTERESTED = "Not Interested"
    PASSED = "Passed"  # site already modern — deliberately not a target


class LeadScoreTier(str, enum.Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class DealOutcome(str, enum.Enum):
    """
    What actually happened with this lead, as opposed to where the
    conversation currently sits (that is LeadStatus).

    These are kept separate on purpose. A lead that said "not now" is
    LOST but may still be Contacted-ish in conversation terms, and a
    status of "Responded" says nothing about whether it became a client.
    Folding the two together would mean marking an outcome erased the
    conversation history, which is the one thing this tool must not do.

    There is deliberately no "Open/Pending" value. None means "no outcome
    recorded yet" — which is the honest state for almost every lead and
    is visibly different from "Lost".
    """

    WON = "Won"
    LOST = "Lost"
    NO_REPLY = "No Reply"


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String, nullable=False, index=True)
    industry = Column(String, nullable=True)
    country = Column(String(2), nullable=False)  # "US" | "NL"
    city = Column(String, nullable=True)
    state_or_province = Column(String, nullable=True)
    address = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    website_url = Column(String, nullable=True)
    google_place_id = Column(String, nullable=True, unique=True, index=True)  # reused as a generic external-source dedupe key (Google place_id or "osm_<type>_<id>")

    # Website assessment — populated by modules/site_assessment.py. Null fields
    # mean "not yet assessed", not zero/false — the frontend must distinguish.
    #
    # has_website is a genuine three-state field, not a plain boolean:
    #   True  = has a real, assessed website
    #   False = a human has explicitly confirmed there is no website. The
    #           only way to reach this is the "Confirm: no website" button on
    #           the lead page, which clears any saved URL and then reassesses —
    #           a blank Re-run Assessment is deliberately refused, because a
    #           half-finished click used to be read as this confirmation.
    #   None  = not yet checked at all. LocationIQ never reports websites,
    #           so every LocationIQ-discovered lead starts here — this is
    #           NOT the same claim as "confirmed no website" and must never
    #           be displayed or scored as if it were.
    has_website = Column(Boolean, nullable=True, default=None)

    # Google Lighthouse's four category scores (0-100), taken straight from
    # PageSpeed. All four are requested in ONE call; the previous version asked
    # for performance only and discarded the other three. None means Google did
    # not return that category — never 0, which would claim a perfect-worst
    # measurement we never took.
    performance_score = Column(Integer, nullable=True)
    accessibility_score = Column(Integer, nullable=True)
    best_practices_score = Column(Integer, nullable=True)
    seo_score = Column(Integer, nullable=True)

    # How many of the four categories contributed to lead_score (0-4).
    # A score built from one category is far weaker evidence than one built
    # from four, and the UI shows the difference rather than hiding it.
    score_coverage = Column(Integer, nullable=True)

    # Had a mobile viewport meta tag (measured from the raw HTML). mobile_friendly
    # is Lighthouse's own viewport audit, which the current PageSpeed no longer
    # returns — so it is normally None. has_viewport is the check that works.
    mobile_friendly = Column(Boolean, nullable=True)
    has_viewport = Column(Boolean, nullable=True)

    has_ssl = Column(Boolean, nullable=True)

    # Is the saved address the business's OWN site? Three-state, like every
    # other check here: True (matches the business), False (a directory, a
    # marketplace or head office's chain site), None (cannot tell from the
    # address — never treated as False). A lead measured on somebody else's
    # page must not be pitched about that page's defects.
    website_is_own = Column(Boolean, nullable=True)
    website_own_note = Column(String, nullable=True)

    # Human-readable finding strings. Real, observed defects ONLY — anything
    # that merely says "we could not check" belongs in assessment_tool_notes.
    # Kept as plain strings because outreach.py and the printable report read
    # them; they are derived from assessment_findings.
    assessment_issues = Column(JSON, nullable=True)  # list[str]

    # Structured findings: [{id, label, detail, severity, category, count}].
    # Keyed on a stable `id`, so the UI decides which fix to recommend from the
    # id rather than by regexing English text.
    assessment_findings = Column(JSON, nullable=True)  # list[dict]

    # Checks that did NOT happen, and why. Never shown to a prospect as a
    # problem — this exists precisely so "couldn't check" stays visibly
    # different from "no problem found".

    # Business responsiveness score (0-100) - how likely they are to engage
    # with outreach. Higher = more likely to respond.
    responsiveness_score = Column(Integer, nullable=True)
    responsiveness_tier = Column(String, nullable=True)
    assessment_tool_notes = Column(JSON, nullable=True)  # list[str]

    assessed_at = Column(DateTime, nullable=True)

    # Mobile-viewport screenshot from the last assessment, stored as a
    # base64 data URI (tens of KB). deferred() keeps it OUT of ordinary lead
    # queries — it's only read by the dedicated /screenshot endpoint — so
    # listing 100 leads doesn't drag 100 images off disk. has_screenshot is
    # the cheap flag the UI uses to know whether one exists.
    website_screenshot = deferred(Column(Text, nullable=True))
    has_screenshot = Column(Boolean, nullable=False, default=False)

    social_profiles = Column(JSON, nullable=True, default=dict)  # {"linkedin": url, ...}

    lead_score = Column(Integer, nullable=True)  # 0-100, produced by modules/scoring.py
    lead_score_tier = Column(
        Enum(LeadScoreTier, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=True,
    )
    score_factors = Column(JSON, nullable=True)  # list of {"reason": str, "points": int} — audit trail

    outreach_email_subject = Column(String, nullable=True)
    outreach_email_body = Column(Text, nullable=True)

    notes = Column(Text, nullable=True)  # freeform — call notes, objections, context

    status = Column(
        Enum(LeadStatus, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
        default=LeadStatus.NEW,
    )
    # Set ONLY when status actually changes (see routers/leads.py) — distinct
    # from updated_at, which bumps on ANY field change (notes, reassessment,
    # etc.) and so can't answer "how long has this lead sat in its current
    # status", which the follow-up-reminder feature needs.
    status_changed_at = Column(DateTime, default=datetime.utcnow)
    suppressed = Column(Boolean, nullable=False, default=False)  # opt-out / do-not-contact

    # What the lead actually produced. None = no outcome recorded yet, which
    # is the honest state for most leads. See DealOutcome for why this is a
    # separate field from `status` and not folded into it.
    deal_outcome = Column(
        Enum(DealOutcome, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=True,
        default=None,
    )
    # When the outcome was set — so "won this month" is a real question
    # rather than a guess. Cleared along with the outcome.
    deal_outcome_at = Column(DateTime, nullable=True)

    # What the deal was worth, in the user's OWN currency. There is no
    # currency column and no conversion anywhere in this app: the user
    # works across 8 countries, and inventing an exchange rate would make
    # a total look authoritative when it is actually a number we made up.
    # Sums are only ever reported per-currency (see modules/deal_value.py).
    deal_value = Column(Float, nullable=True)
    deal_currency = Column(String(3), nullable=True)  # ISO 4217, e.g. "EUR" — set by the user, never inferred

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Soft delete — None means "active, shows in the Leads panel normally".
    # A timestamp means "sent to Recently Deleted", recoverable via
    # /restore. Only the separate /permanent endpoint actually removes the
    # row. This is what makes Undo possible.
    deleted_at = Column(DateTime, nullable=True)

    decision_makers = relationship(
        "DecisionMaker", back_populates="lead", cascade="all, delete-orphan"
    )

    # NOTE on the two Enum columns above (status, lead_score_tier):
    # SQLAlchemy's Enum type persists by member *name* by default (e.g. "NEW"),
    # not member *value* (e.g. "New"). Every string this codebase assigns to
    # these columns — from scoring.py, from the API's LeadUpdate payload — is
    # a *value*-style string ("High", "Contacted"), which would fail a
    # name-based lookup since case differs. values_callable= above forces
    # SQLAlchemy to persist/validate by value instead, matching what the
    # rest of the app actually sends it.


class DecisionMaker(Base):
    __tablename__ = "decision_makers"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    name = Column(String, nullable=True)  # manually entered — see enrichment.py note
    title = Column(String, nullable=True)
    email = Column(String, nullable=True)
    email_verified = Column(Boolean, nullable=False, default=False)
    linkedin_search_url = Column(String, nullable=True)

    lead = relationship("Lead", back_populates="decision_makers")


class LeadActivity(Base):
    """
    A real, append-only log of what actually happened to a lead and when —
    status changes, outreach drafts generated, reassessments run, etc.
    Entries are written at the point each event actually occurs (see the
    relevant endpoints in routers/leads.py); nothing here is inferred or
    backfilled after the fact.
    """

    __tablename__ = "lead_activity"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)
    event_type = Column(String, nullable=False)  # "status_change" | "outcome_change" | "deal_value_change" | "outreach_drafted" | "reassessed" | "suppressed" | "restored" | "enrichment_failed"
    description = Column(String, nullable=False)  # human-readable, e.g. "Status changed from New to Contacted"
    created_at = Column(DateTime, default=datetime.utcnow)


class SuppressionEntry(Base):
    """Do-not-contact list, checked before any outreach draft is generated."""

    __tablename__ = "suppression_list"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, nullable=True, index=True)
    domain = Column(String, nullable=True, index=True)
    reason = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AppSettings(Base):
    """
    Single-row table (id is always 1) holding every setting the Config
    screen edits live. This is the one true source for these values at
    runtime — .env is only used once, on first startup, to seed this row's
    initial defaults (see db/config_service.py). After that, editing here
    takes effect immediately with no server restart, which a .env file
    can't do without re-reading it on every request.

    API keys ARE stored here too, not kept .env-only — this is a
    single-user local tool, not a multi-tenant service, so DB storage is a
    reasonable trade for "no restart needed." They are still never
    returned in full over the API — see schemas.ConfigOut's masking.
    """

    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True, default=1)

    google_places_api_key = Column(String, nullable=True)  # legacy — no longer used for discovery, kept so old DB rows don't error; see locationiq_api_key
    locationiq_api_key = Column(String, nullable=True)
    pagespeed_api_key = Column(String, nullable=True)
    hunter_api_key = Column(String, nullable=True)
    # Brave Search — finds a candidate website for leads that were saved
    # with no URL at all (see modules/website_lookup.py).
    brave_search_api_key = Column(String, nullable=True)

    sender_name = Column(String, nullable=True)
    # The user's own business name, printed on the audit report and the
    # proposal. Optional: when blank, the documents fall back to a
    # "[Your Business Name]" placeholder rather than inventing one.
    business_name = Column(String, nullable=True)
    sender_physical_address = Column(String, nullable=True)
    unsubscribe_base_url = Column(String, nullable=True)
    contact_email = Column(String, nullable=True)

    request_delay_seconds = Column(Float, nullable=False, default=1.5)
    target_countries = Column(JSON, nullable=False, default=lambda: ["US", "NL"])
    target_industries = Column(
        JSON,
        nullable=False,
        default=lambda: ["retail", "professional services", "hospitality", "healthcare", "automotive"],
    )

    # A "Contacted" lead with no status change since this many days ago
    # shows up under the "Needs Follow-Up" filter (see routers/leads.py).
    follow_up_reminder_days = Column(Integer, nullable=False, default=7)

    score_no_website = Column(Integer, nullable=False, default=40)
    score_low_performance = Column(Integer, nullable=False, default=25)
    score_mobile_fail = Column(Integer, nullable=False, default=20)
    score_no_ssl = Column(Integer, nullable=False, default=15)

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
