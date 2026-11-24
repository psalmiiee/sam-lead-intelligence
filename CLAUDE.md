# CLAUDE.md — Lead Intelligence Tool

Permanent instructions for any Claude session working on this project. Place this file in the project root (the folder containing `backend/` and `frontend/`). The long-form history is in `PROJECT_HANDOFF.md`; read both.

## 0. Before you change anything

1. Read this file, then `PROJECT_HANDOFF.md` (especially sections 1, 5, 8 and 9).
2. **Inspect the real project folder.** The handoff's file inventory was reconstructed from delivered zips and may differ from the user's disk. List the files, read the ones you will touch, and compare. If something differs, tell the user; do not assume.
3. Do not override the user's original requirements, add features nobody authorised, remove working functionality, or change the architecture without a demonstrated technical reason **and** the user's permission.
4. When unsure what the user wants, **ask first**. That is one of the user's standing rules.

## 1. What this project is

A local web tool for one user — a web developer — who sells website design. It finds real local businesses with no or weak websites, **proves it with real checks**, and prepares outreach and proposals. It must never present a guess as a finding.

Target countries (8): US, NL, GB, CA, DE, CH, AU, AE. Target industries (13): see `INDUSTRY_TAG_MAP` in `backend/modules/discovery.py`.

## 2. The user's non-negotiable rules

- **Everything real.** No fabricated findings, contact details, statistics, testimonials, or fake sample data presented as real. "I don't know" must look different from "no".
- **No generic emoji, animations or stock images.** Do not add any.
- **No vibe coding.** Every piece of code must actually work, and you must check it before saying it does.
- **Plain HTML/CSS/JS** frontend. No framework, bundler or build step.
- **Ask before building** when requirements are ambiguous.
- **Yellow Pages scraping stays out.** LinkedIn scraping stays out.
- **Discovery returns only businesses with real contact info** (phone, website or social link).
- **Detect, never repair.** The tool reports problems on prospects' websites; it does **not** modify them. No automatic website repair may be built unless the user explicitly authorises it. (Recommended Fixes is guidance for the user only.)
- **The tool never sends email.** Drafts only; `mailto:` just opens a compose window.
- The user is a **programming novice on Windows**. Explain steps simply, in order, for PowerShell and VS Code. They are on the **free Claude plan** (no Claude Code), so changes have been delivered as small zips for them to apply by hand.

## 3. Technology stack (do not swap)

Backend: Python 3.11 (not 3.14), FastAPI, Uvicorn, SQLAlchemy 2.x, Pydantic 2.x + pydantic-settings, httpx. Database: SQLite (`leads.db`). Frontend: plain HTML/CSS/JS served by FastAPI at `/` from `../frontend`. External: LocationIQ (discovery), PageSpeed Insights (performance/mobile/screenshot — needs an API key), Hunter.io (emails). Google Places was abandoned; do not reintroduce it.

Run (Windows): `cd backend` → `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` → `venv\Scripts\activate` → `uvicorn main:app --reload` → `http://127.0.0.1:8000`.

## 4. Architecture in brief

- `backend/main.py` registers routers and mounts the frontend. **`export.router` must stay registered before `leads.router`** (otherwise `/api/leads/export` is captured by `/{lead_id}`). New literal routes like `/deleted` must be declared before `/{lead_id}` in the same router.
- `backend/modules/*` hold logic and take settings as **parameters**; they do not read global settings. `backend/routers/*` read `app_settings` from the database and pass values in.
- Settings and API keys live in the single-row `app_settings` table, edited on the Config screen (live, no restart). `.env` only seeds the first run. Keys are stored in plain text in `leads.db` and are always returned **masked**.
- Frontend pages call `/api/...` through `frontend/js/api.js`. `shared.js` provides `showToast`, `escapeHtml`, badge helpers.
- Database tables: `leads`, `decision_makers`, `lead_activity`, `suppression_list`, `app_settings`. Full columns and endpoints: `PROJECT_HANDOFF.md` sections 4.1–4.2.

## 5. Rules that protect correctness (learned the hard way — keep them)

1. **`has_website` is three-state:** `True` (assessed), `False` (a human **confirmed** no website), `None` (**not yet checked**). Never treat `None` as `False` anywhere — Ledger, Stats, scoring, report, outreach, proposal, fixes. Checks must use `=== false` / `is False`, never truthiness.
2. **Unknown is not a problem.** `has_ssl`, `mobile_friendly`, `performance_score` of `None` mean "couldn't tell". Only confirmed `False` (or score < 50) counts as a finding.
3. **Never write a diagnostic of the tool's own into content aimed at a prospect.** Notes like "PageSpeed Insights was skipped…" are for the user. Outreach filters them (`TOOL_NOTE_PREFIXES`).
4. **Prospect-facing documents refuse un-assessed or ineligible leads** (report, outreach, proposal). Keep that.
5. **Soft delete:** leads have `deleted_at`. Stats and exports exclude deleted leads; discovery still counts them as "seen" so a rescan can't resurrect them. Only the `/permanent` endpoint truly deletes.
6. **Enums are stored by value** (`values_callable`). Do not remove it.
7. **Saving:** every commit goes through `commit_or_rollback(db, what)` from `db/database.py`, never `db.commit()` directly — a failed save must leave the database exactly as it was. See section 8.
8. **SQLite migrations:** `init_db()` creates missing tables, never columns. Any schema change needs a one-time `migrate_*.py` that is idempotent. Changing a column's constraints needs a **table rebuild**: rename, **drop the old table's named indexes** (they keep their names and collide), recreate from the model, copy, drop. Back up `leads.db` first. Test the exact SQL on a fake database with existing rows.
9. **URLs** from users or map data go through `normalize_website_url` (`modules/urls.py`). It rejects odd schemes, userinfo, and private/loopback addresses.
10. **SSL** is judged by a real TLS handshake to port 443 regardless of the URL's scheme, returning `True/False/None`. `True` = certificate verifies; `False` = bad certificate or nothing on 443; `None` = could not tell (timeout/DNS/trust-store failure) — never reported as a problem. The handshake runs against the certifi CA bundle, not the OS trust store. Do not go back to judging by the scheme.
11. **PageSpeed** requires an API key in practice. `google_place_id` is reused as the generic external dedupe key (`osm_<type>_<id>`).
12. **Escape every dynamic string** put into HTML (`escapeHtml`). Data from the map, the web, or the user can be hostile.
12b. **Deal values are never summed across currencies.** The user sells in 8 countries; there is no exchange-rate lookup in this app, so `modules/deal_value.py` returns totals **per currency** and a combined figure would be invented revenue. Win rate is Won ÷ (Won + Lost) — decided leads only — and is `None` (em dash), never `0`, when nothing is decided. Outcome is a separate field from status on purpose; do not fold them together.
13. **Secrets:** never print, log, commit or paste API keys. Do not put `leads.db`, `.env` or `venv/` in version control. The app has no login and is for `127.0.0.1` only; do not expose it without adding authentication.

## 6. Coding conventions (match what exists)

- Python: type hints with `X | None`; FastAPI routers under `/api/<area>`; Pydantic schemas in `schemas.py`; SQLAlchemy `db.query(...)` style as already used; errors raised as `HTTPException` with an **actionable** `detail` (it is shown to the user in a toast). Comments explain **why**, especially for honesty rules — keep them.
- JavaScript: classic scripts, globals, no modules or bundler; an `els` object of `getElementById` references at the top of each page script; `Api` object for requests; toggle visibility with the `hidden` class; HTML ids camelCase. Put pure logic in separate files with a `module.exports` guard (see `fixes.js`, `email-link.js`) so it can be tested in Node.
- CSS: the dark app theme uses CSS variables in `styles.css`; client documents (`report.html`, `proposal.html`) use a separate light theme. **Never replace `styles.css` or `report.css`**; they have pasted-in sections (see `PROJECT_HANDOFF.md` 4.5). Add new styles by giving the user an *append* snippet, or a new stylesheet for a new page.
- Make **minimal diffs** to existing files. Do not reformat unrelated code. Do not add dependencies without asking.
- Match the design: Inter + JetBrains Mono; amber `#f59e0b` primary, blue `#0ea5e9` secondary; High/Medium/Low tier colours amber / `#818cf8` / `#64748b`; green stays for CONNECTED.

## 7. Testing expectations (nothing is "done" until verified)

Run what applies before telling the user a change works:

1. `python -m py_compile` on every changed `.py`; `node -c` on every changed `.js`.
2. HTML-id ↔ JS cross-check: every `getElementById("x")` must exist in that page's HTML.
3. When patching files by script, **assert each replacement matches exactly once**.
4. Network code: stub `httpx` and feed realistic Google/LocationIQ-shaped responses for success, every error status, and malformed data.
5. SSL: test against real local TLS servers made with `openssl` (valid, untrusted, wrong host, expired, refused, plain HTTP, stalled, hang-up, DNS failure).
6. Migrations: run the exact SQL on a fake SQLite database with existing rows and indexes.
7. UI: run the real page script in a small fake DOM that returns `null` for any id missing from the HTML, load scripts in the page's real order, and click the real buttons.
8. Be honest about what you could **not** test (live Google/LocationIQ/Hunter calls usually cannot be run from a build sandbox).
9. After a change, tell the user exactly which files to replace, any migration to run **before** restarting, and what they should see.

## 8. Current development status (as of this handoff)

- **Built and user-confirmed working:** discovery with contact-info filter; three-state website model; assessment (SSL, viewport, PageSpeed, screenshot); scoring; Hunter enrichment; outreach drafting; Config; Stats; Inspect; audit report; bulk select/delete/status with Recently Deleted and undo; sort and filters; notes; activity timeline; follow-up reminders; Recommended Fixes guide; Open in Email App; accuracy fixes (SSL check, URL cleaning, outreach guards).
- **Confirmed working 2026-11-15 [USER]:** screenshot display after Re-run Assessment; `migrate_add_screenshot.py` ran; and a real Hunter lookup (proven with `backend/check_hunter.py` against `microsoft.com`: 5 real emails parsed correctly). All three formerly-unverified items are closed.
- **Hunter failure honesty — built and tested 2026-11-15:** `modules/enrichment.py` used to return `[]` for *every* failure, making a bad key, exhausted quota or dead network indistinguishable from a real "no emails found". A new `EnrichmentFailed` now carries Hunter's own reason (its `errors[].details` read first), raised for non-200s, 200-with-error-body, unparseable JSON, timeouts and connection errors; `[]` means only a genuine "no". Both callers log an `enrichment_failed` activity entry rather than dropping the failure. 15/15 stubbed checks plus a live invalid-key probe. Not yet packaged/installed by the user.
- **Safe save / rollback — built, tested, packaged 2026-11-14 (the user asked for it):** every write commit in the app now goes through `commit_or_rollback(db, what)` in `db/database.py`, which rolls the whole session back on failure and raises a readable HTTP 500 instead of leaving a half-staged change. It sits next to `get_db` on purpose — `get_db` closes the session without committing, so a staged-then-aborted change must be rolled back explicitly or a later request could persist part of it. Use it for **every** new write path; `db.commit()` directly in a router is now a bug. Verified by forcing commits to fail on a copy of `leads.db` (14 checks, the database came out identical). `safe-save-rollback.zip`. Honest limit: a scan killed outright still drops the leads it had not yet written; the next scan re-finds them.
- **Business name + database backup — built, tested, packaged 2026-11-14 (the user approved these on this date, so the database backup button is no longer on the do-not-build list):** `app_settings.business_name` (nullable, via `backend/migrate_add_business_name.py`) is edited on Config and used in proposals (`buildProposalData` / `buildProposalHtml`, `fill()` not `ph()`) and the audit report (`preparedByBusinessRow`); blank stays blank as a highlighted placeholder. `POST /api/config/backup` copies `leads.db` with SQLite's online-backup API through `driver_connection` (safe while running), names files `leads-YYYYMMDD-HHMMSS.db` with a `-2`/`-3` suffix when two land in the same second, and keeps the 10 newest; `GET /api/config/backups` lists them. `GET`/`PATCH /api/config` now turn a missing column into a readable 500 telling the user which `migrate_*.py` to run, because `init_db()` never adds columns. Packaged as `business-name-and-backup.zip` (10 files) with `INSTALL-business-name-and-backup.txt` beside it.
- **PageSpeed messages — diagnosed and fixed, awaiting the user's confirmation in the running app:** the real cause was Google's HTTP 400 `FAILED_DOCUMENT_REQUEST … (net::ERR_CONNECTION_FAILED)`, which means Google could not load *that one site*; the old code blamed the API key for every 400/403. `describe_pagespeed_failure` now reads Google's own `error.message` first (bad key / API disabled / quota / site-specific Lighthouse failure are separated), a timeout is distinguished from a connection error, and an error hidden in an HTTP 200 is surfaced. `report.js` no longer copies such tool notes into the prospect-facing audit report. Offline test: `backend/test_pagespeed_messages.py` (40 checks). Notes already stored on ~51 leads stay until Re-run Assessment. See `PROJECT_HANDOFF.md` 5.5.
- **Three approved features — wired in and CONFIRMED BY THE USER in the running app ("everything looks good"):** (1) "Search for their website" links, (2) a proposal page for no-website businesses, (3) a "Confirm: no website" button. `lead-detail.html` loads `js/lead-links.js` before `lead-detail.js`, has a Verify row (`searchWebLink`, `searchMapsLink`, `confirmNoWebsiteBtn`) in the Registered Entity card, and a `proposalLink`; `lead-detail.js` fills the link hrefs from `buildSearchLinks(lead)`, shows `proposalLink` only when `has_website === false` and the lead is not suppressed, **refuses a blank Re-run Assessment** (pointing at the Confirm button), and confirms "no website" only through that button, which clears any saved URL before reassessing. **Packaged 2026-11-14** as `lead-detail-3-features.zip` (7 files, plus `INSTALL-3-features.txt` alongside it); one thing remains: the automated simulated-browser run was never done — Node.js is not installed on the user's machine, so `node -c` and the two Node test files cannot run there and `tests/js_smoke_check.py` (a quote/bracket scanner, **not** a parser) was the stand-in — **superseded 2026-11-15: Node.js IS installed (v26.13.1), so real JS tests now run.** Use `node --check` for syntax and `node tests/test_outcome_ui.js` (54 checks, `tests/fake_dom.js` provides the fake DOM) for behaviour. Do not repeat the old "no Node.js" claim without running `node --version` first. **Unchecked-lead note — FIXED 2026-11-14 with the user's approval:** discovery (`routers/leads.py`) now writes "Use the search links in the Verify row to find the real URL… If you've looked properly and there really isn't one, click \"Confirm: no website\"." instead of the old "run it with the field blank" text. The note still begins with "Website not yet checked", which `outreach.py` filters. Only new leads get the new wording; existing leads keep their old note.

- **Website findings and honest scoring — built, tested, packaged as `real-findings-and-scoring.zip` (81,702 bytes, 20 files) with `INSTALL-real-findings-and-scoring.txt` (never installed or seen in a browser):** the tool now detects real problems worth fixing instead of attaching a random error percentage. Five bugs fixed: (1) the SSL check used Windows' stale trust store and flagged valid certificates — now uses the certifi bundle; trust-store failures return `None`, not `False`; (2) the mobile check depended on a Lighthouse `viewport` audit the current PageSpeed no longer returns — now reads the viewport tag from the page's own HTML; (3) the tool asked PageSpeed for performance only and discarded accessibility, best practices and SEO — now keeps all four Google category scores; (4) a failed check silently changed the score (53 of 64 assessed leads had no PageSpeed result) — a lead Google could not measure is now **NOT SCORED** ("Categories measured: N of 4", never 0 or a guess); (5) tool failures were stored as findings — they now live in `assessment_tool_notes`, visibly different from real problems. Score formula: `100 − mean(Google's available category scores)` (equal weight, no hand-picked weights) for a business with a website; 100 for no website; unscored when nothing was measured. New file `backend/modules/site_findings.py` turns audits into id-keyed findings. New migration `migrate_add_site_findings.py` adds 7 nullable columns (idempotent). New script `recheck_ssl_findings.py` is dry-run by default (`--apply` to write). Tests: `test_site_findings.py` 25/25, `tests/test_fixes.js` 84/84. Updated: `site_assessment.py`, `scoring.py`, `db/models.py`, `schemas.py`, `routers/leads.py`, `create_test_lead.py`, `requirements.txt` (added `certifi`), `test_pagespeed_messages.py` (45/45), and `js/fixes.js`, `js/lead-detail.js`, `js/report.js`, `js/dashboard.js`, `js/config.js` + `config.html`, `css/styles.css` (two appended blocks only). **CRITICAL: the user's `leads.db` is missing 11 columns the code expects (`accessibility_score`, `best_practices_score`, `seo_score`, `score_coverage`, `has_viewport`, `assessment_findings`, `assessment_tool_notes`, `deal_outcome`, `deal_outcome_at`, `deal_value`, `deal_currency`) and the app cannot read it until both migrations run, in order: `migrate_add_deal_outcome.py` then `migrate_add_site_findings.py`.** Each is idempotent and safe to run twice; neither touches existing data.

- **Refresh pacing — fixed 2026-11-18 (not yet user-confirmed in the browser):** the No Website Found batch only has 3 live leads, but each did a Brave search that slept 2.5 s *inside* `website_lookup.find_website`, so the batch waited 7.5 s before any network time. Pacing now lives only in `routers/leads.py`: it counts no-match searches as real calls, sleeps once between calls, never after the last, and skips the delay entirely when no Brave key is configured. A live probe measured ~2.9 s per Brave call; the remaining wait for this batch is the Config `request_delay_seconds` (currently 2.5 s) × (leads − 1). Unchecking "Look up missing websites on the web" makes this batch instant. Tests: `test_refresh_all.py` 60/60, `tests/test_refresh_ui.js` 43/43.

## 9. How to continue

1. Do section 0.
2. Take the first unfinished item in `PROJECT_HANDOFF.md` section 9. Currently: the user's confirmation of the PageSpeed messages in the running app, installing and checking the packaged three features, and the unverified items in 9.3 (screenshot display, the screenshot migration, a real Hunter lookup).
3. Deliver changes the way this user can apply them (small targeted zip mirroring `backend/` and `frontend/`; whole-file replacement; CSS as append snippets; a migration script when the schema changes) with beginner-level, step-by-step instructions — unless you have direct file access, in which case edit in place but keep every rule above.
4. Update this file and `PROJECT_HANDOFF.md` when status changes.

## 10. Do not, without the user's explicit permission

- Modify or "repair" any prospect's website, or build anything that could.
- Send email automatically, or scrape LinkedIn or Yellow Pages.
- Reintroduce Google Places; rebuild or re-architect working parts; swap the stack.
- Build the unapproved ideas: scheduled scans, login/hosting. (The database backup button was approved and built 2026-11-14; **win/lost + deal-value tracking was approved by the user and built 2026-11-15** — see `PROJECT_HANDOFF.md` section 9.6. Do not extend it without asking: no exchange rates, no cross-currency totals, no "Open/Pending" outcome value.)
- Add emoji, animations, stock images, invented sample data, or unverified claims in any prospect-facing text.
