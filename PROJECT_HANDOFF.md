# PROJECT HANDOFF — Lead Intelligence Tool

Place this file in the project root (the folder that contains `backend/` and `frontend/`), next to `CLAUDE.md`.

## 0. How to read this document (read first)

**What this is.** A record of an existing project and its history, so a new Claude session can continue without the original conversation. It does not ask for any redesign, refactor or rebuild.

**How the facts were gathered.** The original Claude workspace was reset several times, so no live copy of the project was available. The file inventory below was **reconstructed** by overlaying every zip delivered to the user, in the order delivered, newest file version winning, and then reading that reconstructed code. The user's real folder may differ: they apply changes by hand, and they also have files this reconstruction cannot see (`.env`, `leads.db`, `venv/`, `__pycache__/`). **A new session must inspect the real project folder first and treat this inventory as expected, not guaranteed.**

**Evidence tags used throughout**

| Tag | Meaning |
|---|---|
| `[CODE]` | Verified by reading the reconstructed source |
| `[USER]` | The user reported this in the conversation |
| `[TESTED]` | Passed offline tests run by Claude (stubbed network, real local sockets, fake databases) |
| `[INFERRED]` | Reasonable conclusion, not directly confirmed |
| `[UNVERIFIED]` | Could not be confirmed; ask the user |

**Secrets.** No real keys appear here. Placeholders look like `<YOUR_KEY>`. Once, an API-key-like token was pasted into the chat by accident (the user said it was a mistake). It was never used. If it was real, it should be revoked.

---

## 1. Original instructions and rules (recovered from the conversation)

### 1.1 Rules about how to build (the user's own words, in order of appearance)

- "don't vibe code the app"
- "don't use generic animation emoji and image"
- "don't use generic code make sure all the code are working for the project"
- "ask question before you build"
- "dont build anything yet wait till i give you all my prompts" — later released by: "start building now" (after the first Stitch design exports arrived).
- "dont hallucinate, do not vibe code and make sure you check everything properly… i want everything to be real cause i'm helping to solve real problem in the market space and also creating job for myself."
- For design prompts: "a strict command, no vibe code, no hallucination, no fake content… strictly exactly what the prompt says."
- "i'm a novice in programming" — instructions must be step by step, in plain language, for **Windows / PowerShell / VS Code**.
- The user is on the **free Claude plan and cannot use Claude Code**, so asked for files to be sent to them to apply by hand in VS Code. Delivery has therefore been small zips (see Appendix A).

### 1.2 The product the user asked for

- A tool that "goes through the internet and gets companies and businesses details" so the user can **build websites for them**; target companies in **the USA and the Netherlands** (later widened — see 1.4).
- **Plain HTML/CSS/JS** for the frontend. No design references existed, so design direction came from Google **Stitch** (the user ran prompts there and uploaded the exports).
- The user pasted a "Lead Generation Research Assistant" specification. Its requirements, as pasted: find businesses with outdated, non-functional, generic or **no** website; for each, gather company name/type, website URL with a quality assessment, contact details, decision-makers, social profiles, industry and size, pain points, and a High/Medium/Low priority; produce a lead package and a personalised cold-email template; prefer small/medium businesses (10–200 employees), exclude enterprises; favour industries where web presence drives revenue (retail, professional services, hospitality, healthcare, automotive); 5–10 leads per request; verify accuracy; flag hiring/expansion and seasonal timing.
  - **Not implemented from that spec** `[CODE]`: employee-count filtering, hiring/expansion flags, seasonal timing, multi-source cross-verification. The README lists employee-count filtering as intentionally absent.

### 1.3 Corrections and reversals the user made

- **Yellow Pages:** originally the data source. Claude advised against scraping it (terms of service, fragility). The user first asked for a real scraper and accepted the risk, then said: "lets remove it, i do not want to include yellowpages." **It was removed and must stay out.** `[USER]`
- **Google Places:** set up, then abandoned (see section 7). The user chose LocationIQ: "i will go with locationiq."
- **Leads had only a name and address:** the user said that's useless without contact details and asked: "set it to only provide leads that has contact information only." This is now a hard rule in discovery.
- **Wrong "No website" claims:** after real LocationIQ results all showed "No Website Found", Claude explained the data source never reports websites. The user chose the full fix ("option B"): a three-state website status plus manual verification (section 8).
- **Scope growth the user explicitly requested:** more industries (13 now), more countries (8 now), a real Inspect panel, bulk select/delete with undo, sorting and an issue filter, plus all five suggested features (bulk status, follow-up reminders, notes, screenshot in report, activity timeline).
- **Colour:** the user chose to keep green for the CONNECTED status pill.
- **"Make the tool fix the errors itself?"** The user asked whether the tool could fix SSL / viewport problems on prospects' sites. Claude said no (it would be unauthorised access to someone else's site, and the tool has no credentials) and built a *guide* instead (Recommended Fixes). **The user has not authorised any automatic repair.** The user's handoff request repeats this: detection and repair stay separate.

### 1.3a Things the user asked for that are narrower than they sounded

- **Inspect panel** was first chosen as "a shareable/printable audit report you could send to a prospect"; the user later specified a full Inspect page with clickable country / industry / issue rows that jump to the Leads panel pre-filtered, plus Recently Deleted. Both exist: the per-lead audit report is `report.html`; the Inspect page is `inspect.html`.
- **Leads panel filters:** the user asked for industry and country dropdowns. They already existed as the GEO and IND filters and were extended with the new lists.

### 1.4 Current scope (as authorised)

- Countries (8): US, NL, GB (shown as "UK"), CA, DE, CH, AU, AE.
- Industries (13): retail, professional services, hospitality, healthcare, automotive, construction & home services, beauty & wellness, fitness & recreation, real estate, food & beverage, pet services, financial services, education & training.

### 1.5 Postponed, excluded or not yet authorised

See section 8.4.

---

## 2. Project overview

**Name:** Lead Intelligence Tool (UI branding: "LEAD INTEL").

**Purpose.** The user is a web developer building a business around website design and development. The tool finds real local businesses with no or weak websites, proves it with real checks, and prepares outreach and proposals. It never fabricates findings.

**Problem solved.** Finding prospects who genuinely need a website, knowing which ones are worth contacting, and approaching them with specific, true observations.

**Users.** One person (the owner) running it locally on their own computer. There is no multi-user support and no login.

**Main functions** `[CODE]`: discovery by industry/city/country; website verification; website health checks (SSL, mobile viewport, speed, screenshot); scoring and tiers; contact enrichment; email drafting; pipeline tracking; stats; client-facing audit report; recommended-fix guide; proposal template.

**Expected final product.** A local web app (FastAPI + plain HTML/CSS/JS) the owner uses daily to find, verify, contact and track prospects.

---

## 3. Technical architecture

### 3.1 Stack `[CODE]`

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI 0.115.0, Uvicorn 0.30.6, SQLAlchemy 2.0.35, Pydantic 2.9.2, pydantic-settings 2.5.2, httpx 0.27.2, python-dotenv 1.0.1 |
| Database | SQLite file `leads.db` (default `DATABASE_URL=sqlite:///./leads.db`) |
| Frontend | Plain HTML/CSS/JS, no framework, no build step. Google Fonts: Inter, JetBrains Mono, Newsreader |
| Serving | FastAPI serves `../frontend` at `/` via `StaticFiles(html=True)`, same origin, so there is no CORS friction |
| Run | `cd backend` → activate venv → `uvicorn main:app --reload` → open `http://127.0.0.1:8000` |

**Python version.** Python 3.14 fails to install `pydantic-core` (no prebuilt wheel; it tries to compile Rust). The user's working setup is **Python 3.11** created with `py -3.11 -m venv venv`. `[USER]`

### 3.2 External services

| Service | Used for | Key | Status |
|---|---|---|---|
| LocationIQ (OpenStreetMap data) | Business discovery (Search → Nearby → Lookup) | `locationiq_api_key` | Working `[USER]` |
| Google PageSpeed Insights API | Performance score, mobile viewport audit, LCP, screenshot | `pagespeed_api_key` | **Needs a key** (keyless quota is exhausted). Key added; user reported everything working afterward `[USER]` |
| Hunter.io | Email discovery by domain | `hunter_api_key` | Key saved, shows CONNECTED `[USER]`; real lookup results never reported `[UNVERIFIED]` |
| Google Places API (New) | Original discovery | `google_places_api_key` (legacy column) | **Abandoned**, see 7.3 |
| Google Stitch | UI design generation | — | Design tool only; not part of the app |

### 3.3 Settings and API keys (important)

- `backend/config.py` reads `.env` (names in 3.4) but **only to seed the database once**, on first run `[CODE]`.
- After that, the `app_settings` table (single row, id = 1) is the live source, edited from the **Config screen**. Changes apply without a restart. `[CODE]`
- **Keys are stored in plain text in `leads.db`.** The API only ever returns them masked (`••••••••1234`). Never put `leads.db` or `.env` in version control or share them. `[CODE]`
- There is **no authentication**. It is a local-only tool. Do not expose it beyond `127.0.0.1` without adding a login. `[CODE]`
- `main.py` sets CORS `allow_origins=["*"]` with a comment to tighten before any public deployment. `[CODE]`

### 3.4 `.env` / settings names `[CODE]`

`GOOGLE_PLACES_API_KEY` (legacy), `LOCATIONIQ_API_KEY`, `PAGESPEED_API_KEY`, `HUNTER_API_KEY`, `SENDER_NAME`, `SENDER_PHYSICAL_ADDRESS`, `UNSUBSCRIBE_BASE_URL`, `REQUEST_DELAY_SECONDS` (default 1.5), `DATABASE_URL`.
Note `backend/.env.example` is stale (see 5.5).

### 3.5 How the parts communicate

Browser pages call `/api/...` through `frontend/js/api.js` (a thin fetch wrapper with error handling). Routers call modules; modules call external APIs with httpx. Settings, keys, thresholds and scoring weights are read from `app_settings` at request time and passed into modules as parameters; modules do not read global settings. `[CODE]`

---

## 4. Project structure (reconstructed; 51 files)

```
lead-gen-tool/                       <- project root
├── CLAUDE.md                        <- this handoff's companion (to be placed here)
├── PROJECT_HANDOFF.md               <- this file
├── README.md                        <- STALE, see 5.5
├── backend/
│   ├── main.py                      app, router registration, /api/status, static mount
│   ├── config.py                    Settings (.env seed values)
│   ├── schemas.py                   Pydantic request/response models
│   ├── requirements.txt
│   ├── .env.example                 STALE
│   ├── db/
│   │   ├── database.py              engine, session, init_db()
│   │   ├── models.py                tables (below)
│   │   └── config_service.py        get_app_settings(), mask_key()
│   ├── modules/
│   │   ├── discovery.py             LocationIQ discovery (country/industry maps live here)
│   │   ├── site_assessment.py       SSL + viewport + PageSpeed checks
│   │   ├── screenshots.py           screenshot extraction/validation (pure)
│   │   ├── urls.py                  normalize_website_url (pure)
│   │   ├── scoring.py               deterministic scoring
│   │   ├── enrichment.py            Hunter.io + LinkedIn search link
│   │   └── outreach.py              email draft builder
│   ├── routers/
│   │   ├── leads.py                 lead CRUD, discovery, reassess, outreach, delete/restore, bulk, activity, screenshot
│   │   ├── export.py                CSV/JSON export
│   │   ├── config.py                Config API, clear suppression list
│   │   └── stats.py                 Stats API
│   ├── migrate_*.py (7)             one-time SQLite migrations (list in 4.4)
│   ├── create_test_lead.py          inserts a fake test lead (manual UI testing)
│   ├── test_enrichment.py           tries Hunter on a domain
│   ├── test_pagespeed_messages.py   offline test of the PageSpeed failure messages (40 checks)
│   └── check_pagespeed_screenshot.py  diagnostic: what PageSpeed returns
└── frontend/
    ├── index.html  + js/dashboard.js    Leads panel
    ├── lead-detail.html + js/lead-detail.js   Lead page (also loads js/fixes.js, js/email-link.js)
    ├── config.html + js/config.js       Config screen
    ├── stats.html + js/stats.js         Stats
    ├── inspect.html + js/inspect.js     Inspect (clickable breakdown + Recently Deleted)
    ├── report.html + js/report.js       Client-facing audit report (printable)
    ├── css/styles.css                   app theme (dark) — see 4.5
    ├── css/report.css                   report theme (light) — see 4.5
    └── js/shared.js, js/api.js          shared helpers, API client
```

### 4.1 API endpoints `[CODE]`

Registration order matters. `export.router` is registered **before** `leads.router` so `GET /api/leads/export` is not captured by `GET /api/leads/{lead_id}`. Do not reorder.

```
GET     /api/status
GET     /api/leads                      ?country &industry &min_score &status &issue &sort &include_deleted
GET     /api/leads/export               ?format=csv|json
GET     /api/leads/deleted
POST    /api/leads/discover
POST    /api/leads/bulk-delete
POST    /api/leads/bulk-status
GET     /api/leads/{lead_id}
PATCH   /api/leads/{lead_id}
DELETE  /api/leads/{lead_id}            soft delete
GET     /api/leads/{lead_id}/screenshot
GET     /api/leads/{lead_id}/activity
POST    /api/leads/{lead_id}/restore
DELETE  /api/leads/{lead_id}/permanent
PATCH   /api/leads/{lead_id}/decision-makers/{dm_id}
POST    /api/leads/{lead_id}/suppress
POST    /api/leads/{lead_id}/draft-outreach
POST    /api/leads/{lead_id}/reassess
GET     /api/config
PATCH   /api/config
DELETE  /api/config/suppression-list
GET     /api/stats
```
Sort values: `pitch_desc` (default in the UI; strongest confirmed defect first — see 5.8), `score_desc score_asc date_desc date_asc name_asc name_desc`. Unknown values are refused with a 400.

Issue filters, as the Ledger dropdown offers them: `pitchable` (Worth Pitching), `no_website`, `no_ssl`, `page_error`, `site_offline`, `page_errors` (any page or SSL error), `low_performance`, `slow_lcp`, `blocking_time`, `needs_followup` (a Ledger-only reminder filter — `apply_issue_filter(..., allow_followup=False)` refuses it inside the bulk refresh), plus the stored finding ids in `FINDING_ID_ISSUES`. **Seven filters were retired 2026-11-25** — `not_checked`, `partly_unchecked`, `js_errors`, `accessibility`, `seo`, `layout_shift`, `no_viewport` — because none of them could select a lead worth emailing about; the API now returns 400 for them rather than silently matching nothing. `mobile_fail` was also removed: it read `mobile_friendly`, which is `None` on every lead (see 5.5).

### 4.2 Database tables `[CODE]`

- `leads`: id, company_name, industry, country, city, state_or_province, address, phone, website_url, google_place_id *(reused as the generic dedupe key; holds `osm_<type>_<id>`)*, has_website, performance_score, mobile_friendly, has_ssl, assessment_issues, assessed_at, website_screenshot *(deferred)*, has_screenshot, social_profiles, lead_score, lead_score_tier, score_factors, outreach_email_subject, outreach_email_body, notes, status, status_changed_at, suppressed, created_at, updated_at, deleted_at — plus the columns added by the later migrations: `accessibility_score`, `best_practices_score`, `seo_score`, `score_coverage`, `has_viewport`, `assessment_findings`, `assessment_tool_notes`, `deal_outcome`, `deal_outcome_at`, `deal_value`, `deal_currency`, `website_is_own`, `website_own_note`
- `decision_makers`: id, lead_id, name, title, email, email_verified, linkedin_search_url
- `lead_activity`: id, lead_id, event_type, description, created_at
- `suppression_list`: id, email, domain, reason, created_at
- `app_settings`: id, google_places_api_key *(legacy, unused)*, locationiq_api_key, pagespeed_api_key, hunter_api_key, sender_name, sender_physical_address, unsubscribe_base_url, contact_email, request_delay_seconds, target_countries, target_industries *(neither has a UI)*, follow_up_reminder_days, score_no_website, score_low_performance, score_mobile_fail, score_no_ssl, updated_at

**Enum storage.** `status` and `lead_score_tier` use `values_callable` so they are stored by value ("High", "Contacted"), not by name. Removing this breaks saving. `[CODE]`

### 4.3 Frontend pages `[CODE]`

| Page | Purpose |
|---|---|
| `index.html` | Leads ledger: filters (country, industry, score, status, issue), sort, search, bulk select/delete/status, Discover panel, CSV export, "Recently Deleted" link |
| `lead-detail.html` | One lead: assessment, score breakdown, notes, decision-maker fields, social links, **Recommended Fixes**, activity, deal outcome, outreach draft (copy / **Open in Gmail** / mark sent), suppress, status, Re-run Assessment, link to audit report and proposal |
| `config.html` | API keys (masked), sender identity, request delay, follow-up threshold, scoring weights, export, clear suppression list |
| `stats.html` | Counts only from real data (totals, tiers, statuses, geography, industries, confirmed issues) |
| `inspect.html` | Clickable country / industry / issue / follow-up rows that open the Leads panel pre-filtered; Recently Deleted with Undo and Delete Permanently |
| `report.html` | Printable, light-theme audit report for a prospect; refuses un-assessed leads; screenshot with an include/exclude checkbox |

### 4.4 Migrations (one-time; run **before** restarting the server)

`migrate_add_contact_email.py`, `migrate_add_locationiq_key.py`, `migrate_has_website_nullable.py` *(table rebuild, creates `leads.db.bak` first)*, `migrate_add_deleted_at.py`, `migrate_add_notes_and_status_tracking.py`, `migrate_add_follow_up_days.py`, `migrate_add_screenshot.py`, `migrate_add_deal_outcome.py`, `migrate_add_site_findings.py`, `migrate_add_own_site_flag.py` *(adds `website_is_own` + `website_own_note`; a bare ADD COLUMN, no table rebuild)*. All are idempotent. `init_db()` creates *missing tables* only, never missing columns, which is why these exist. The user reported working behaviour after each phase, so the early ones were presumably run `[INFERRED]`; `migrate_add_screenshot.py` was confirmed by the screenshot appearing in the running app. **`migrate_add_own_site_flag.py` must be run before `backfill_own_site.py`, and both before the app is expected to show the "their site?" verdicts.**

### 4.5 CSS delivery quirk (important)

`styles.css` and `report.css` are **never replaced**. Additions were delivered as snippets the user pastes at the **end** of the existing file:

| Snippet | Goes at the end of |
|---|---|
| `append-to-styles.css` (not-checked chips, unscored tier) | `css/styles.css` |
| `append-bulk-action-bar.css` | `css/styles.css` |
| `append-clickable-rows.css` | `css/styles.css` |
| `append-report-screenshot.css` | `css/report.css` |

A check of every CSS class used by the pages found none unstyled once these are applied (the leftovers are JS hook classes). The new proposal page ships its own stylesheet (`css/proposal.css`) so nothing needs appending.

---

## 5. Development progress

### 5.1 Implemented `[CODE]`

Discovery (LocationIQ: geocode city → Nearby POI by industry tag → batched Lookup for website/phone/socials → clean URLs → keep only businesses with real contact info); the three-state website model; assessment (SSL check, viewport check, PageSpeed four categories, reachability check, screenshot); scoring; Hunter enrichment; outreach drafting; Config screen; Stats; Inspect; audit report; soft delete / restore / permanent delete; bulk delete and bulk status; sorting and filters; notes; activity timeline; follow-up reminders; Recommended Fixes guide; **Open in Gmail**; "Worth Pitching" list and pitch-strength sort; rebuild proposals; own-site judgement; two proposals (first site vs rebuild); win/lost + deal value; database backup; migrations; diagnostics. The 2026-11-25 → 2026-11-29 additions are detailed in 5.8.

### 5.2 Tested

Claude's offline tests `[TESTED]`: every Python file compiles; every JS file passes `node --check`; HTML-id ↔ JS cross-checks; migrations on fake databases (including the index-name collision in the table rebuild); screenshot extraction against 18 malformed shapes; PageSpeed code path against stubbed responses for every status; the SSL check against **real local TLS servers** (valid, untrusted, wrong host, expired, refused, plain HTTP, stalled, hang-up, DNS failure — 11/11); URL normalisation (13 valid, 28 invalid/unsafe); outreach guards; discovery end-to-end against a fake LocationIQ; a simulated-browser run of the real `lead-detail.js` (20 checks); proposal-template logic; the PageSpeed failure messages (now **54/54**); website findings + scoring; the recommended-fixes logic (**84/84**); outcome UI (**54/54**).

**Re-run 2026-11-29 while updating this document** (Node.js v26.13.1 is installed; the old "Node.js is not installed" claim in earlier revisions of this file is wrong and must not be repeated): `test_pitch_sort.py` 18/18, `test_site_offline.py` 18/18, `test_own_site.py` 21/21, `test_outreach_priority.py` all passed, `test_refresh_all.py` 77/77, `test_site_findings.py` all passed, `test_pagespeed_messages.py` 54/54, `tests/test_proposal_template.js` 51/51, `tests/test_refresh_ui.js` 89/89, `tests/test_outcome_ui.js` 54/54, `tests/test_fixes.js` 84/84, `tests/test_email_link.js` 17/17. All 8 files in `frontend/js/` parse cleanly with `node --check`; both changed Python files pass `py_compile`. What these still do **not** prove: that any of it looks right in a real browser against the live server — that remains the user's check.

What the user reported working `[USER]`: server start; Config (keys saved, CONNECTED); exports; lead detail; Stats; Inspect; audit report rendering; real discovery results from LocationIQ; bulk select/delete/undo; sort and issue filter; notes and bulk status; activity timeline; follow-up reminders; PageSpeed after adding a key ("everything is perfect"); the accuracy fix; the fix guide and email button; **the three approved features of section 5.7 — the Verify row and its two search links, the Create Proposal link, and the Confirm: no website flow — checked in the running app and reported as "everything looks good".**

### 5.3 Partially implemented

- **Unchecked-lead UX — FIXED 2026-11-14 (user approved the wording):** discovery used to store a "not yet checked" note telling the user to "run it with the field blank…", which the lead page now refuses. `backend/routers/leads.py` now writes: "Website not yet checked — this data source doesn't report websites for every business. Use the search links in the Verify row to find the real URL, paste it into the Website field and click \"Re-run Assessment\". If you've looked properly and there really isn't one, click \"Confirm: no website\"." The prefix still begins with "Website not yet checked", so `outreach.py`'s `TOOL_NOTE_PREFIXES` keeps it out of email. **Only newly discovered leads get the new text**; leads already in the database keep their old note (no stored data was rewritten). Verified: `py_compile` exit 0.

### 5.4 Outstanding (approved, not built) — see section 9.

### 5.5 Known bugs, stale text and limits

- **`README.md` is stale** `[CODE]`: says PageSpeed "works keyless at low volume" (false); titled "Why Google Places instead of Yellow Pages"; lists `discovery.py` as Google Places; says employee-count filtering is absent because "Google Places doesn't expose this".
- **`.env.example` is stale** `[CODE]`: no `LOCATIONIQ_API_KEY`; still describes Google Places; says PageSpeed works keyless.
- **Website findings and scoring — FIXED (this session) and packaged as `real-findings-and-scoring.zip` (81,702 bytes, 20 files), installed notes alongside it as `INSTALL-real-findings-and-scoring.txt`.**

  **The problems that were actually there:**
  - The SSL check used Windows' out-of-date trust store, so it reported perfectly valid certificates as broken. Verified live from this machine: rivian.com, budgens.co.uk, hollandandbarrett.com, premier-stores.co.uk, acceptanceinsurance.com all failed the old check and pass now. Six of your leads carried that false finding, each inflated by the SSL weight. The check now uses the certifi CA bundle.
  - The mobile check never worked: it depended on Lighthouse's `viewport` audit, which the current PageSpeed no longer returns. mobile_friendly was empty for every lead ever scored, and the 20-point mobile weight never fired. The tool now reads the viewport tag from the page's own HTML, which works.
  - The tool asked PageSpeed for performance only and threw away accessibility, best practices and SEO — Google's own four carefully calculated scores, returned in one response. It now keeps all four.
  - A failed check silently changed the score: 53 of 64 assessed leads have no PageSpeed result, so the old code gave them no performance penalty while an identical site that got a response was penalised. A lead Google could not measure is now **NOT SCORED** (never 0, never a guess), and the lead page shows "Categories measured: N of 4".
  - Tool failures were stored as findings ("PageSpeed check failed…" sat beside real problems). They now live in their own field, assessment_tool_notes, so "couldn't check" is visibly different from "found a problem".

  **The score:** a priority score 0–100. For a business with a website: `100 − mean(Google's available category scores)`, all four weighted equally. No website: 100. Nothing measured: unscored. No weights to tune, so the four weight boxes were removed from the Config screen and replaced with an explanation.

  **New backend files:** `modules/site_findings.py` (turns audits into real, id-keyed findings), `migrate_add_site_findings.py` (7 new nullable columns, idempotent), `recheck_ssl_findings.py` (live re-check + optional `--apply`; moves old tool diagnostics out of findings, corrects false SSL verdicts, recomputes every stale score). New tests: `test_site_findings.py`, `tests/test_fixes.js`. Updated: `site_assessment.py`, `scoring.py`, `db/models.py`, `schemas.py`, `routers/leads.py`, `create_test_lead.py`, `requirements.txt`, `test_pagespeed_messages.py`, and the four frontend scripts. Verified on a copy of the database: all 200 leads survive, 10 false SSL findings corrected, 50 old PageSpeed failure strings moved to tool notes, every stored score recalculated to `100 − mean`, nothing deleted or rewritten behind the user's back.

  **CRITICAL — the database is not current:** the user's `leads.db` is missing 11 columns that the code on disk expects (`accessibility_score`, `best_practices_score`, `seo_score`, `score_coverage`, `has_viewport`, `assessment_findings`, `assessment_tool_notes`, `deal_outcome`, `deal_outcome_at`, `deal_value`, `deal_currency`). The current code cannot read the database at all (`no such column: leads.accessibility_score`). The fix is to run BOTH migrations from step 4 of `INSTALL-real-findings-and-scoring.txt`, in order:
      .\venv\Scripts\python.exe migrate_add_deal_outcome.py
      .\venv\Scripts\python.exe migrate_add_site_findings.py
  Each is safe to run twice and neither touches existing data. The app will not load leads until both are run.

- **`config.py` comments** still say PageSpeed works keyless `[CODE]`.
- **Screenshot display not confirmed** `[UNVERIFIED]`: the feature is built and tested against stubs, but the user never explicitly said a screenshot appeared. Whether Google's response includes `final-screenshot` for these requests has never been observed.
- **PageSpeed failure messages — DIAGNOSED AND FIXED (2026-11-04), awaiting the user's confirmation in the running app** `[CODE]` + `[TESTED]` + live reproduction.
  - **What the user's data showed:** `leads.db` held 54 leads with a PageSpeed note — 51 with the old generic "check failed or timed out" text (all assessed 2–8 October, i.e. before `pagespeed-key-fix`), and **3 dated 23 October saying "rejected your API key (HTTP 400)"**: leads #124, #164, #165.
  - **Live reproduction** with the user's saved key (`check_pagespeed_screenshot.py`): #124 and #165 return **HTTP 400 `Lighthouse returned error: FAILED_DOCUMENT_REQUEST … (Details: net::ERR_CONNECTION_FAILED)`** — Google's own browser could not connect to *that site*. #164 returns **HTTP 500 `NO_FCP`** — the page loaded but painted nothing. The API key was valid for all three; the "rejected your API key" message was false.
  - **Fix in `backend/modules/site_assessment.py`:** `describe_pagespeed_failure(status, has_key, google_message)` reads Google's `error.message` first and separates: invalid/expired key, API not enabled on the project, permission refused, quota (429, keyless vs keyed), and site-specific Lighthouse failures (quoting `net::…` / `NO_FCP` detail and saying explicitly that the key is not the problem). Timeouts and connection errors now produce different messages; a `{"error": …}` inside HTTP 200 and `lighthouseResult.runtimeError` are read; a non-JSON 200 and a missing `lighthouseResult` are explained. **No scoring change.** Every message still starts with "PageSpeed Insights" so `outreach.py`'s `TOOL_NOTE_PREFIXES` keeps it out of email.
  - **Fix in `frontend/js/report.js`:** the audit report used to paste any "PageSpeed …" issue into the prospect-facing performance finding — a tool diagnostic in a client document, contrary to CLAUDE.md §5.3. It now uses only a real measurement (the LCP note, or a score sentence, or the neutral "Performance data was not available…").
  - **Evidence:** `backend/test_pagespeed_messages.py` — 40 offline checks, **40/40 passing**, using the real captured 400/500 bodies above plus documented key/API-disabled/quota shapes, timeout, connect error, malformed JSON, HTTP-200-with-error, runtimeError and a full `assess_website` pass.
  - **Still true:** the old stored note remains on those 51 leads until each is reassessed; no historical data was rewritten. Moving a lead to the new wording requires Re-run Assessment (which re-checks the site) — the tool does not invent a past result.
- **Data coverage:** LocationIQ/OpenStreetMap data has thin phone/website/social coverage, so some city/industry combinations return few leads after the contact-info filter. This is a property of the data, not a bug.
- **Unchecked leads need manual work:** discovery cannot confirm "no website". A human must verify.
- **Employee count, hiring, seasonality:** not provided by the data source; not built.
- **Windows PowerShell:** every new terminal needs `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` before `venv\Scripts\activate`.
- **Ad-blocker extension** once broke the Config page in the user's normal Chrome window; Incognito worked.
- **`target_countries` / `target_industries`** in `app_settings` are stored but have no UI and are not read by discovery.

### 5.6 Failed approaches and what replaced them

| Tried | Why it failed | Replaced by |
|---|---|---|
| Yellow Pages scraping | Terms of service, fragile, user later excluded it | Removed |
| Google Places API (New) | Needs paid billing (free tier removed Feb 2025 per third-party sources); the user's billing account was closed; `403 PERMISSION_DENIED` | LocationIQ |
| Hunter.io signup | "not able to verify it to provide access to the Free plan" | Resolved by the user |
| `.env`-only settings | Needed a restart | Database-backed `app_settings` |
| `has_website` as a boolean | Treated "unknown" as "no website" (false claims) | Three-state `True/False/None` |
| Keyless PageSpeed | Shared daily quota exhausted (HTTP 429) | User-supplied key + specific error messages |
| Naive SSL check | Said "no valid SSL" for `http://` URLs, timeouts, DNS failures and bare domains, AND for sites whose certificates Windows' stale trust store does not know | Real-handshake check against the certifi bundle; anything our trust store cannot verify returns None (not a finding) |
| Enum by name | `"High"` ≠ `"HIGH"` crash | `values_callable` |
| Router order | `/export` captured by `/{lead_id}` | `export.router` first |
| Stats counted deleted leads | Soft delete added later | All counts filter `deleted_at IS NULL` |

### 5.7 Exact point where development stopped

The user had approved items 1–3 from a list of suggestions (their reply to "Want me to start with 1 to 3?" was "Continue", which Claude read as a yes `[INFERRED]`):

1. "Search for their website" links on the lead page (web search + Google Maps)
2. A proposal page for no-website businesses, filled in from the lead
3. An explicit "Confirm: no website" button (replacing the blank-field trick)

**Done (new files only; delivered separately as `WIP-proposal-tools-NOT-INTEGRATED.zip`):**
`frontend/js/lead-links.js`, `frontend/js/proposal-template.js`, `frontend/js/proposal-page.js`, `frontend/proposal.html`, `frontend/css/proposal.css`, and two Node test files (6 + 28 checks, all passing).

**Wired in and CONFIRMED BY THE USER in the running app** ("everything looks good"): `lead-detail.html` loads `js/lead-links.js` before `lead-detail.js`, adds the Verify row (`searchWebLink`, `searchMapsLink`, `confirmNoWebsiteBtn`) to the Registered Entity card and a `proposalLink` beside "View Audit Report". `lead-detail.js` gained the element refs, fills the two search hrefs from `buildSearchLinks(lead)` and `proposalLink` from the lead id (hidden unless `has_website === false` and the lead is not suppressed), refuses a **blank** Re-run Assessment with a message pointing at the Confirm button, rewrote the "Not checked yet" card wording, and added `handleConfirmNoWebsite` (refuses while the Website field has text; confirm dialog; clears a saved URL with `updateLead(id,{website_url:null})`; then `reassessLead`; refreshes activity). No backend change was needed — the reassess endpoint still treats a missing URL as the deliberate confirmation, now reached only through the button.

**Still not done:** packaging as a zip, and the automated simulated-browser run from the original plan. **Node.js is not installed on this machine**, so `node -c` and the two Node test files could not be run — `tests/js_smoke_check.py` (a quote/bracket scanner, not a parser) was run on the frontend scripts instead, and every `getElementById` id in `lead-detail.js` was cross-checked against the HTML by hand. The user's own check in the browser is what stands in for the automated run.

**After these documents were written** the user reported the PageSpeed message in 5.5. Then on 2026-11-04 the user approved starting with the PageSpeed diagnosis and fix: it was reproduced live against their own key (HTTP 400 `FAILED_DOCUMENT_REQUEST … net::ERR_CONNECTION_FAILED` and HTTP 500 `NO_FCP`), and fixed in `backend/modules/site_assessment.py` and `frontend/js/report.js` (details in 5.5, 40/40 offline checks). At that point the three features in this section were still un-integrated; they have since been wired into `lead-detail.html` / `lead-detail.js` and confirmed by the user in the running app (see the paragraph above).

Separately, a Claude Doc named "Website Proposal Template — Business Without a Website" was created for the user (a fill-in-the-blanks document; viewer link `https://claude.ai/artifact/GUxCAoYm47uhaBsrJdtGYH`). It is independent of the app.

---

### 5.8 Work completed 2026-11-25 → 2026-11-29

Everything in this section was written **in place** with direct file access (there are no zips for it — see Appendix A). Each item names its commit so the code can be read against the claim. Test counts are the ones re-run on 2026-11-29 (section 5.2), not just what a commit message said.

1. **`5c4a95d` — the browser stopped serving yesterday's JavaScript.** `StaticFiles` sent no `Cache-Control`, so the browser guessed generously, kept running the old `dashboard.js` after an edit, and the change looked like it had never been made. `backend/main.py` now serves frontend files with `no-cache`; the ETag still makes an unchanged file a cheap 304. API responses are untouched.
2. **`dc6d349` — "Worth Pitching" and a second kind of proposal.** `issue=pitchable` narrows the Ledger to leads with a defect worth emailing an owner about (55 of 199 at the time), each row carrying the one sentence you would actually say, ordered by what it costs the business. Both documents now exist: a **first-site proposal** for `has_website === false`, and a **rebuild proposal** for a site with a measured defect that quotes only the defects actually found, never what was not measured. Eligibility and the measured-defect list live in `proposal-template.js` so the button, the proposal page and the pitch line cannot disagree. Cross-checking the pitch against the email and the report found five real bugs, all fixed: `outreach.py` ranked `assessment_issues[0]` instead of the defect worth pitching (36 of 55 emails opened with a raw "N instance(s) found." count); `site_findings.py` prefixed the count instead of appending it; mixed content was invisible to the pitch while the email ranked it first, and now ranks at SSL priority; a valid certificate with unencrypted parts was chipped "NO SSL" and now reads "MIXED CONTENT"; `mobile_fail` was removed because it read `mobile_friendly`, which is `None` on every lead.
3. **`62bab6f` — seven issue filters retired.** `not_checked`, `partly_unchecked`, `js_errors`, `accessibility`, `seo`, `layout_shift` and `no_viewport` could not select a single lead worth emailing about. They are gone from the Ledger, the refresh panel and the Inspect counts, and the API refuses them with a 400 instead of quietly matching nothing. **Nothing was deleted:** the finding ids and category scores behind them are untouched, so the pitch lines, chips, fixes and reports still read every measurement.
4. **`9d8f45e` — Worth Pitching narrowed to defects the owner would agree with.** A slow largest image (`slow_lcp`) was putting 46 leads into the list whose sites otherwise score 52–94; the owner checks, finds a fast site, and stops believing the email. `slow_lcp` is no longer a pitch on its own. The list now means: no site, no padlock, unusable on a phone, a page that does not load, or a Google mobile score under 50. Those leads stay in the database and under their own filters.
5. **`ffedd73` — only pitch leads whose saved site is actually theirs.** A defect measured on a directory page, a marketplace listing or a chain's own site is a real measurement but not the business's problem. New `modules/own_site.py` judges the saved address against the company name and is deliberately conservative: an unmatched name stays **`None` ("cannot tell"), never "not theirs"**. Stored as `website_is_own` / `website_own_note` (migration `migrate_add_own_site_flag.py`, backfill `backfill_own_site.py`), set on every future assessment, excluded from the pitch list only when `False`, and shown in the Ledger as **NOT THEIR SITE** with the reason on hover. Worth Pitching fell 46 → 30; the 25 "cannot tell" leads stay visible for a human glance. Also added `refresh_unmeasured.py` and `run_batches.ps1`.
6. **`3e9272f` — franchise agent pages are head office's site.** Agent pages on `statefarm.com`, `agents.allstate.com`, `agency.nationwide.com` and similar were judged "own site" because the business name shares a word with the domain, so genuinely unusable leads sat in the pitch list; those hosts are now chain sites. `refresh_unmeasured.py --ids` re-checks specific leads only — for the ones a single tool blocked that are reachable from a browser.
7. **`1f40d97` — a saved website that does not load is now proven, not assumed.** A dead domain used to look like a failed measurement: no score, no findings, nothing to say. The assessment now checks reachability **first** and, when the domain does not resolve or refuses the connection, records one honest high-severity finding (`site_offline` — the site does not open) and offers it as a new-website lead. A site that merely **times out** is left as "could not decide", never "offline". Worth Pitching counts `site_offline`, and both the Ledger and the refresh panel offer a Site Offline filter.
8. **`63b8c51` — a sender with no domain can still opt people out.** CAN-SPAM needs a working opt-out, not specifically a web link. With no unsubscribe URL configured, the footer now says to reply with "stop", so the `example.com` placeholder is gone. Compliance now needs the sender name and postal address only.
9. **`2212189` — the Ledger sorts by pitch strength, not lead score.** `lead_score` is `None` whenever the site could not be measured, so sorting by it put every dead or unopenable website **last** — the strongest pitches at the bottom. Score is also a guess at how attractive a business looks, not at whether the pitch lands. `pitch_desc` orders by the tier of the most visible **confirmed** defect: 0 site offline · 1 browser security warning · 2 unusable on a phone · 3 slow page · 4 scripts throwing errors · 5 lesser findings. Slow deliberately outranks broken scripts (a page the owner can watch take 18 seconds is not arguable; one console error is easy to dismiss). The sort reads only findings that already exist, so an unknown check never lifts a lead into a tier and a lead with nothing proven sorts last. `test_pitch_sort.py` 18/18.
10. **`ae9e549` — the plain-language outreach drafts are kept as a re-runnable record.** The generator only produces the metric-jargon version ("Cumulative Layout Shift measured 0.556"), which a shop owner cannot parse, and there is no per-lead override in the API. 36 drafts were written by hand against each lead's measured findings and stored straight into the database, so that row was the only copy. `backend/_write_plain_emails.py` restores them — it is overwritten whenever "Generate email" is pressed — and it refuses to run if a draft contains tool diagnostics (PageSpeed, Lighthouse, API key) or a placeholder domain, and leaves the compliance footer and opt-out intact.
11. **Outreach now opens Gmail's web compose, not a `mailto:` link.** On this machine the `mailto:` handler opens the **Gmail desktop app**, which is not what the user wants, and a browser with no mail app set silently swallowed the click. `frontend/js/email-link.js` gained `buildGmailComposeUrl()` (`https://mail.google.com/mail/?view=cm&fs=1&tf=1&to=…&su=…&body=…`) with its own length cap (`GMAIL_MAX_LENGTH` 7000); past it the body is dropped and copied to the clipboard instead of arriving half-empty. `lead-detail.js` opens the URL in a **new tab** (`window.open(url, "_blank", "noopener")`) so the lead screen stays put, and its toasts now say "Gmail" rather than "your email app". The button reads **Open in Gmail**. Still true: the tool never sends — the user presses Send. `tests/test_email_link.js` 17/17.
12. **Outreach wording and the compliance footer.** "for small and mid-sized businesses" is now "for **various businesses and business organizations**" in `modules/outreach.py` and in all 36 stored drafts — the user's own correction. The footer sign-off now matches Config exactly: `Samuel Ajayi` / `General Hospital, Omu-Aran 251103, Kwara, Nigeria` (verified against `app_settings.sender_name` and `.sender_physical_address` on 2026-11-29). `CLAUDE.md` §2 was corrected to describe the Gmail-compose behaviour and to record that the user refused storing mailbox credentials (2026-11-27).
13. **New client deliverable (not app code):** `norfolk-hideaways-website-suggestions.md` — a three-point plain-language recommendations document for Norfolk Hideaways, built from a live PageSpeed run.

**Honest limits for this section:** the pitch list, own-site judgement, site-offline finding and Gmail button have been unit-tested but **not** each seen in the running browser by the user since the changes; the 36 stored drafts were written against measurements taken at the time and are not re-verified when sent (see the re-check rule in 5.9).

---

### 5.9 Outreach rules and the approved template (house style)

These are the user's own standing decisions, given between 2026-11-25 and 2026-11-28. They are repeated in `CLAUDE.md` §2; this is the long form.

**The rules**

1. **Wording.** "I build and fix websites for **various businesses and business organizations**." Never "small and mid-sized businesses" or "small businesses" — the user sells to law firms, an academy, an optometrists' college and a capital firm, and the narrow phrase lowers how large prospects rank him.
2. **Sign-off.** "Best,\nSam". "Sam" is what he is called; `Samuel Ajayi` is his full name and is also correct. Neither is a bug.
3. **Compliance footer.** A blank line, `---`, then the name and the postal address from `app_settings.sender_physical_address` (currently `General Hospital, Omu-Aran 251103, Kwara, Nigeria` — the user changed it to match his Gmail account), then the opt-out line. With no unsubscribe URL configured the opt-out is **reply "stop"**; the old `example.com` placeholder is gone (`63b8c51`). Compliance needs the sender name and postal address only.
4. **Re-check before sending.** Run the assessment per lead immediately before its email goes out, then make the draft match what the site does today. No batch refreshes, no batch rewrites.
5. **Two or three suggestions, maximum.** A follow-up document stays at two or three points. The email promises "two or three specific fixes", so a seven-point audit dump contradicts it. This was an explicit correction from the user.
6. **Plain language.** Findings in plain English, never metric jargon ("Cumulative Layout Shift measured 0.556" is not acceptable in a prospect email). No tool diagnostics of any kind — `outreach.py`'s `TOOL_NOTE_PREFIXES` filters stored notes, but a newly written draft must not contain them either.
7. **Never sends.** Drafts only; "Open in Gmail" pre-fills the web compose window and the user presses Send (5.8.11). No credentials are stored, ever.

**The template — the approved draft on lead 134 (Max Wiley & Co.)**, reproduced word for word from `outreach_email_body`; only the line wrapping is reflowed, and the subject line is shown for context because it is stored in its own column. Before writing any draft, read this row from the database (`SELECT outreach_email_body FROM leads WHERE id = 134`) rather than trusting this copy, because that row is the reference the user actually approved.

```
Subject: maxwileysolicitors.co.uk shows a 'Not secure' warning

Hi there,

When I opened maxwileysolicitors.co.uk, the browser flagged the connection as
'not secure' - the certificate isn't trusted, and 11 items on the page load
without encryption. So a visitor gets a warning before they reach you and for a
firm asking people to trust it and have some peace of mind on their legal
problems, the error on your website sounds like bad luck because the warning
suggests the people behind the site are not careful, and that could raise
doubts in the mind of someone who was looking for a solicitor.

However, on a mobile phone the site also shows a full desktop layout shrunk
down, making the text too small to read without pinching the screen. Simply
because the desktop layout is trying to fit itself on a phone screen which
shouldn't be designed that way, the website should have both a desktop screen
and the mobile phone screen layout.

I build and fix websites for various businesses and business organizations.
Want me to send you two or three specific fixes? Free, no obligation either
way.

Best,
Sam

---
Samuel Ajayi
General Hospital, Omu-Aran 251103, Kwara, Nigeria
Don't want emails like this? Reply with "stop" and I won't contact you again.
```

**The shape to copy** (this is the part that matters — the wording above is one instance of it):

1. **Opening finding.** Name the site, say what the browser or the test actually showed, in plain words, with the one real number.
2. **Consequence, tied to that business.** "…for a firm asking people to trust it… sounds like bad luck because…, and that could raise doubts in the mind of someone who was looking for a solicitor." The consequence is specific to what the business does, not a generic "this hurts conversions".
3. **Second finding, introduced with "However, …"**, then "**Simply because** … **, the website should** …" — one sentence of cause, one of the fix.
4. **The offer.** The "various businesses and business organizations" line, then "Want me to send you two or three specific fixes? Free, no obligation either way."
5. **Sign-off and footer** as above.

The alternating rhythm ("…sounds like bad luck because…" / "However, … Simply because…") is deliberate: two findings, each explained through its effect on that specific business, and no third. See 5.8.10 for the script that restores these drafts after "Generate email" overwrites them.

---

## 6. Functional workflow (as built)

1. **Discover.** User picks industry (13), city, country (8) and clicks Run Scan. The backend geocodes the city (LocationIQ Search with `countrycodes`), fetches up to **50** places of that industry within **20 km** (Nearby; industry → OSM tag map in `discovery.py`), looks up extra tags in batches of **3** (Lookup, the API's own cap), cleans any website with `normalize_website_url`, **drops any business with no phone, website or social link**, and returns up to 20. Already-seen businesses (including soft-deleted ones) are skipped.
2. **Website status** (three states) `[CODE]`:
   - `True`: a real address exists and was assessed.
   - `False`: a human **confirmed** there is no website.
   - `None`: **not yet checked** (the default for LocationIQ leads without a found website). Never displayed, scored or written about as "no website".
3. **Website health inspection** (`assess_website`):
   - Normalise the address (bare `example.com` → `https://example.com`; reject junk, private/loopback IPs, odd schemes).
   - **SSL:** real TLS handshake to port 443 regardless of the URL's scheme. `True` = certificate verifies; `False` = bad certificate or nothing on 443; `None` = could not tell (timeout/DNS) — which is never reported as a problem. Runs in a worker thread.
   - **Viewport:** fetches the page and notes a missing `<meta name="viewport">` as an issue (does not by itself set `mobile_friendly`).
   - **PageSpeed (mobile strategy, performance category, 90 s timeout):** performance score, Lighthouse viewport audit → `mobile_friendly`, LCP note, and the final screenshot. Failures produce specific messages (e.g. "shared keyless quota is exhausted — add a key").
4. **Detection of technical abnormalities.** Stored as `assessment_issues` plus `has_ssl`, `mobile_friendly`, `performance_score`. Only *confirmed* findings are counted (`False`, never `None`).
5. **Screenshot capture.** `final-screenshot` from PageSpeed (a mobile-viewport image of the last frame of the lab load, not a full page), validated (base64, JPEG/PNG/WebP only, ≤1.5M chars) and stored as a data URI in a deferred column; served as a real image at `/api/leads/{id}/screenshot`. Overwritten on every reassessment.
6. **Scoring** (only when assessed): no website +40, else low performance (<50) +25, mobile fail +20, no SSL +15; capped at 100; High ≥ 60, Medium ≥ 30, else Low. Weights are editable in Config; thresholds are fixed. Un-assessed leads have no score ("Not Scored").
7. **Enrichment.** Hunter.io domain search runs when a website is known and no decision-maker email exists. Decision-maker *names* are entered by hand; the tool only generates a LinkedIn search link (no LinkedIn scraping).
8. **Outreach.** Draft only; nothing is ever sent by the tool. Refused for suppressed leads and for leads whose website is un-checked. The opening line uses the first genuine site finding; the tool's own notes (e.g. "PageSpeed Insights was skipped…") are filtered out. Requires sender name, address and unsubscribe URL in Config (CAN-SPAM / GDPR footer). **Open in Email App** builds a `mailto:` link (long drafts are copied to the clipboard instead of truncated); it only opens a compose window.
9. **Audit report** (`report.html`): light, printable, per lead; refuses un-assessed leads; editable summary; screenshot with an include checkbox (a site that blocks Google's test bot would otherwise show an error page to a prospect).
10. **Recommended Fixes** (lead page): shown only for confirmed findings — no website, SSL, mobile, performance — with detected evidence, why it matters and steps; "Copy as checklist". **This is guidance for the user, not an automatic repair.**
11. **Pipeline:** statuses New / Contacted / Responded / Not Interested / Passed; follow-up filter (Contacted with no status change for N days, default 7); notes; activity log (status changes, drafts, reassessments, suppress, restore); soft delete with Recently Deleted; suppression list.

**Detection versus repair (mandatory).** The tool detects and reports. It never modifies a prospect's website, and no feature that does so has been authorised.

---

## 7. External services and configuration

### 7.1 LocationIQ
- Token created on locationiq.com with no card `[USER]`; pasted into Config → LocationIQ → Save Key → Save Changes. Free tier ≈ 5,000 requests/day (third-party sources; not verified from the vendor).
- Endpoints used `[CODE]`: `https://us1.locationiq.com/v1/search`, `/v1/nearby`, `/v1/lookup`. Lookup accepts **3** IDs per call.
- Working: real US results were returned and displayed `[USER]`.
- Trade-off: Nearby returns only name/address/coordinates; website/phone/social come from OpenStreetMap tags via Lookup, when a mapper added them.

### 7.2 PageSpeed Insights
- Endpoint: `https://www.googleapis.com/pagespeedonline/v5/runPagespeed` with `strategy=mobile`, `category=PERFORMANCE`.
- **Keyless calls return 429 (shared daily quota exhausted)** — confirmed by the user's own diagnostic run. A free key from Google Cloud (enable "PageSpeed Insights API", create an API key) is required in practice. Third-party sources say no billing account is needed. Key goes in Config.
- `python check_pagespeed_screenshot.py example.com` (venv active, in `backend/`) prints exactly what Google returns for screenshots (structure only).

### 7.3 Google Maps / Places
- Attempted `Places API (New)` using a "Maps Platform API Key" from Google Cloud. Result: **403 PERMISSION_DENIED**; the billing account showed "This billing account is closed". Google Places now needs paid billing. **Abandoned.** A legacy `google_places_api_key` column and setting remain but nothing uses them. A Google Maps *link* (not an API) is part of the planned search-links feature.

### 7.4 Hunter.io
Key saved in Config; shows CONNECTED `[USER]`. `python test_enrichment.py <domain>` exists; a real lookup result was never reported `[UNVERIFIED]`.

### 7.5 Claude / "Gateway" configuration
**No record of any Claude gateway, proxy or API-key configuration exists in this conversation.** The app does not call any Claude API. If the user expects one, it comes from another session and cannot be verified here. `[UNVERIFIED]`

### 7.6 Troubleshooting that occurred
| Symptom | Cause / fix |
|---|---|
| `running scripts is disabled` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (per terminal) |
| `pydantic-core` build error | Use Python 3.11, not 3.14 |
| `cd backend` fails | Terminal opened in the wrong folder; open the project folder in VS Code first |
| "no such column" after an update | Run the migration script **before** restarting |
| Page shows a stale version | Hard refresh (Ctrl+Shift+R) |
| `node` is not recognized in PowerShell | **Re-check this before believing it.** Node.js **IS** installed on this machine — v26.13.1 at `C:\Program Files\nodejs\node.exe`, verified 2026-11-15. An older entry here claimed it was absent (checked 2026-11-04); that was either wrong then or has since changed. The app itself does not need Node; only `node --check` and the `tests/*.js` files do. If `node` is genuinely not recognised, open a NEW PowerShell (PATH is read at launch) and try `node --version`. |
| 429 from PageSpeed | Add a PageSpeed key in Config |
| 403 / billing from Google Places | Not used any more |
| Config page error in normal Chrome only | Ad-blocker extension; use Incognito or disable it for 127.0.0.1 |
| Site "down" | The terminal running uvicorn was closed; restart it |
| Email button does nothing | No default email app (in Chrome, let Gmail handle email links) |

---

## 8. Important decisions

### 8.1 Mandatory requirements (the user's, or the user's explicit boundaries)
1. Everything real: no fabricated findings, contact details, statistics, testimonials or placeholder data shown as real.
2. No generic emoji, animations or stock images.
3. Working, verified code; check before claiming it works.
4. Plain HTML/CSS/JS frontend.
5. Ask before building when something is ambiguous.
6. Only businesses **with real contact info** are returned by discovery.
7. Yellow Pages stays out.
8. Detection only: **no automatic repairs of prospects' websites** without explicit authorisation.
9. Explain steps simply for a Windows novice.

### 8.2 Technical decisions already agreed (change only with the user's permission)
- FastAPI + SQLAlchemy + SQLite; settings and keys in the `app_settings` table.
- The three-state `has_website`; "unknown" is never presented as "no website" anywhere (Ledger, Stats, report, outreach, proposal).
- Soft delete with `deleted_at`; Stats and exports exclude deleted leads; discovery still treats deleted leads as "seen".
- `export.router` registered before `leads.router`.
- Enums stored by value.
- Drafts only; `mailto:` opens a compose window and never sends.
- No LinkedIn scraping (search link only); decision-maker names are manual.
- Scoring weights and thresholds as in section 6.
- Client documents (audit report, proposal) use a light theme; the app uses the dark "Terminal Slate Intelligence" theme (Inter + JetBrains Mono; amber `#f59e0b` primary, blue `#0ea5e9` secondary, score colours High amber / Medium `#818cf8` / Low `#64748b`; green kept for CONNECTED).
- `google_place_id` is reused as the generic external dedupe key.
- Delivery: small targeted zips; whole-file replacement for HTML/JS/Python; append-only snippets for the two existing stylesheets.

### 8.3 Optional improvements (not requested; suggest only)
~~Replace stale README / `.env.example` / `config.py` comments~~ (done 2026-11-14, see 9.4); ~~update the stored unchecked-lead note wording~~ (done 2026-11-14, see 5.3); ~~a "Your Business Name" field in Config~~ (done 2026-11-14, see 9.4); making a clearly missing viewport tag count as a mobile failure when PageSpeed is unavailable (Claude advised skipping it).

### 8.4 Not authorised (do not build without asking)
- Any automatic fix of a prospect's website.
- Win/lost status with deal value (still proposed, not approved).
- Git/`.gitignore` setup (suggested only).
- Scheduled/recurring scans; login/hosting; sending email automatically; scraping LinkedIn or Yellow Pages.

---

## 9. Immediate next steps (priority order)

1. ~~**Diagnose the reported PageSpeed message**~~ **DONE 2026-11-04** (section 5.5): reproduced live, messages made exact in `site_assessment.py`, prospect-facing leak removed from `report.js`, 40/40 offline checks. **Remaining:** the user confirming it in the running app (open a lead whose site is down or blocks Google, click Re-run Assessment), and deciding whether to migrate the old stored note on the ~51 leads (that requires reassessing each site; nothing is rewritten behind their back). No scoring change was made.
2. **The three approved features — WIRED IN, CHECKED BY THE USER IN THE RUNNING APP ("everything looks good"), not packaged.** What was done, exactly as planned: `lead-detail.html` loads `<script src="js/lead-links.js">` *before* `lead-detail.js`, adds `proposalLink` (hidden unless `has_website === false` and the lead is not suppressed) and the Verify row (`searchWebLink`, `searchMapsLink`, `confirmNoWebsiteBtn`) in the Registered Entity card; `lead-detail.js` has the new refs, fills the search hrefs from `buildSearchLinks(lead)` and `proposalLink` from `proposal.html?id=<id>`, adds `handleConfirmNoWebsite` (refuse while the Website field has text → confirm dialog → clear a saved URL with `updateLead(id,{website_url:null})` → `reassessLead` → refresh activity), makes **Re-run Assessment refuse a blank field** with a message pointing at Confirm, and rewrites the "Not checked yet" card wording. The WIP files were reused unchanged; **no backend change was needed**.
   - **(a) PACKAGED 2026-11-14:** `lead-detail-3-features.zip` (16,486 bytes) in the project root holds exactly the 7 files, under `frontend/…` paths mirroring the project; `INSTALL-3-features.txt` gives the beginner steps. No migration, no database change, no CSS append. Verified: all 7 present in the archive, 39/39 ids in `lead-detail.js` and 11/11 in `proposal-page.js` exist in their HTML, script order correct. Note: `INSTALL-3-features.txt` should be shipped alongside the zip (it is not inside it).
   - **Still to do:** (b) the automated simulated-browser run from the original plan (stub `fetch`; two `confirm()` outcomes; API call order; link hrefs; proposal-link visibility; the proposal page's four states). **The blocker was false** — Node.js *is* installed (v26.13.1; see section 9.6's correction), so this can now be written. A working harness now exists in `tests/fake_dom.js` + `tests/test_outcome_ui.js` and can be extended to the proposal page and the `confirm()` paths rather than restarted from scratch.
   - ~~(c) the stale "field blank" note~~ **DONE 2026-11-14** with the user's permission — the wording approved by the user is now written by discovery (see 5.3).
   - **Checks that did run:** `tests/js_smoke_check.py` on the frontend scripts (quote/bracket scan — the stand-in for `node -c`), and a hand cross-check of every `getElementById` id in `lead-detail.js` against `lead-detail.html` (all 40 present). No product Python file changed (`tests/js_smoke_check.py` is new and compiles).
3. ~~**Ask the user to confirm the unverified items**~~ **ALL THREE CLOSED 2026-11-15 [USER]:**
   - **Screenshot display — CONFIRMED WORKING** by the user in the running app ("yes a screenshot appears") after Re-run Assessment.
   - **`migrate_add_screenshot.py` — confirmed run** (implied: screenshots render, which needs the column).
   - **A real Hunter lookup — CONFIRMED WORKING END TO END 2026-11-15.** `backend/check_hunter.py` (new, kept: read-only diagnostic that reads the key from `leads.db`, masks it, sends exactly one request, prints status / Hunter's own error / email count, writes nothing) was run twice by the user: `firstformowers.com` → HTTP 200, 0 emails (a genuine "no"); `microsoft.com` → HTTP 200, 5 emails, all `verification=valid`, and the app's parsing maps `value` / `verification.status` / `first_name` / `last_name` / `position` correctly. **The Hunter path and key are real and working.**
3b. **DONE 2026-11-15 — Hunter failure honesty fix (found while closing item 3):** `modules/enrichment.py` returned `[]` for every non-200 status, a timeout and a connection error — so a bad key, exhausted quota or dead network looked *exactly* like "Hunter searched and found no emails". That breaks the project's core rule ("I don't know" must look different from "no"), and it was the same class of bug already fixed in the PageSpeed messages. Now: a new `EnrichmentFailed` exception carries a readable one-sentence reason built by `describe_hunter_failure` (Hunter's own `errors[].details` and error id read **first**, then 401/403/429/5xx as fallbacks); a 200 carrying an error body, unparseable JSON, `httpx.TimeoutException` and `httpx.HTTPError` all raise it; `[]` now means only a real "no emails". Both callers in `routers/leads.py` catch it — a failed lookup never sinks a whole scan, but is written to the lead's timeline as an `enrichment_failed` activity entry (renders with no frontend change; the item is via `_log_activity`, so it rides the existing `commit_or_rollback`). `test_enrichment.py` reports the distinction too. **Verified:** 15/15 offline stubbed checks (200+empty→`[]`; 200+emails parsed; 401, 403, 429, 500, 200-with-error-body, non-JSON, timeout, connection error all raise with the right wording; no key still `EnrichmentNotConfigured`; no website still `[]`), plus a **live** probe with a deliberately invalid key that returned "Hunter rejected the lookup (No user found for the API key supplied)" — proving the failure path against Hunter itself, not just stubs. `main` and both routers import cleanly. Files changed: `backend/modules/enrichment.py`, `backend/routers/leads.py`, `backend/test_enrichment.py`, `backend/db/models.py` (comment only). **Not yet packaged into a zip or installed-checked in the running app.**
4. **DONE 2026-11-14 — the four approved items** ("do 1,2,3,4"):
   - **(1) Stale text** — `README.md` and `backend/.env.example` rewritten (LocationIQ, PageSpeed key required in practice, Python 3.11 + PowerShell setup, three-state website status); `backend/config.py`, `backend/db/models.py` and `backend/test_enrichment.py` comments corrected. Still containing the word "keyless" (lower priority, test/migration scripts only): `check_pagespeed_screenshot.py:40`, `migrate_add_locationiq_key.py` header, `test_pagespeed_messages.py:197`.
   - **(2) Screenshot migration + real Hunter lookup** — **NOT verified by Claude**; needs the running app (item 3 above).
   - **(3) "Your Business Name"** — `AppSettings.business_name` column (nullable), in `ConfigOut` / `ConfigUpdate` / `_to_out`, `migrate_add_business_name.py` (idempotent), Config input, and used by `buildProposalData` / `buildProposalHtml` (via `fill()`) and the report's `preparedByBusinessRow`. Blank stays blank — a highlighted placeholder, never an invented name.
   - **(4) Database backup** — `POST /api/config/backup` (SQLite online-backup API via `driver_connection`, so it is safe while the app runs; keeps the 10 newest) and `GET /api/config/backups`; Config screen button. Same-second backups got a `-2`, `-3` … suffix after testing showed they overwrote each other (found and fixed 2026-11-14).
   - `GET`/`PATCH /api/config` now return a readable 500 naming the missing column when a migration has not been run, instead of a raw SQLAlchemy traceback (the app's `init_db()` creates missing tables but never missing columns).
   - **Packaged** as `business-name-and-backup.zip` (24,360 bytes, 10 files) with `INSTALL-business-name-and-backup.txt` beside it (not inside).
   - **Verified:** 25 offline checks, plus a live FastAPI run against a *copy* of `leads.db` (200 leads): pre-migration error message, migration, business_name load/PATCH/clear, backup created, backup readable with all 200 leads and settings, listing, two backups kept, retention capped at 10, leads still readable afterwards. The real `leads.db` was never written to.
5. **DONE 2026-11-14 — safe save / rollback** (the user asked for it after pointing out that a dropped connection leaves the database intact, which is true — the real gap was a failure *during* a save):
   - `commit_or_rollback(db, what)` in `db/database.py` wraps every write commit: on failure it rolls the whole session back and raises a readable HTTP 500 ("Could not save X. Nothing was changed, so your existing data is intact — try again."). It lives next to `get_db` because `get_db` closes the session without committing, so a staged-but-aborted change can never be written by a later request.
   - Applied to **all 11** `db.commit()` sites in `routers/leads.py` (reassess, discover, bulk delete/status, update/delete/restore/permanent delete, decision-maker edit, suppress, draft outreach), the 2 in `routers/config.py`, and the first-run seed in `db/config_service.py`. No `db.commit()` remains in a router.
   - **Verified** (14 checks, real FastAPI app against a *copy* of `leads.db`): forcing the commit itself to fail during Re-run Assessment, bulk status and a settings save left the database byte-for-byte identical (same lead scores/timestamps, same activity count, same settings), the user got the readable message, and normal saves worked again afterwards. Real `leads.db` untouched.
   - Packaged as `safe-save-rollback.zip` (11,573 bytes, 4 files) with `INSTALL-safe-save-rollback.txt` beside it. **Install order matters:** `business-name-and-backup.zip` first, this one second — both touch `backend/routers/config.py`.
   - **Honest limit:** discovery commits once at the end, so if the process is killed outright mid-scan the not-yet-written leads are dropped (nothing corrupted; the next scan re-finds them). Per-lead commits were considered and rejected: slower on SQLite, and a killed scan would then leave only part of a list.
6. **DONE 2026-11-15 — win/lost + deal-value tracking** (the user approved it: "go ahead and set up the 3"):
   - **Design decision, made rather than silently assumed:** outcome is a **separate field** (`deal_outcome`), not extra `LeadStatus` values. Status is where the conversation is; outcome is what it produced. Folding them together would erase the conversation state the moment an outcome was recorded. There is deliberately **no "Open" value** — `None` means "no outcome recorded yet", which is honestly different from "Lost".
   - New `DealOutcome` enum (`Won` / `Lost` / `No Reply`) in `db/models.py`, plus four nullable columns on `leads`: `deal_outcome`, `deal_outcome_at`, `deal_value`, `deal_currency`.
   - **No cross-currency summing, anywhere.** `modules/deal_value.py` returns totals per currency and refuses to combine. There is no exchange-rate lookup in this app, so a single combined figure would be invented revenue. The helper also drops a value with no currency instead of assuming one.
   - **Win rate is Won ÷ (Won + Lost)** — decided leads only, so a pipeline of unanswered emails cannot drag it down. `None` (shown as an em dash) when nothing is decided yet, deliberately not `0`, which would claim losses that never happened.
   - Only `Won` deals count toward value. `won_without_value` is reported so an incomplete total is *labeled* incomplete rather than looking final.
   - `routers/leads.py` PATCH validates the outcome against the enum (giving a 400 listing valid values instead of a DB-level LookupError/500), refuses negative values and >2dp, and normalises currency to upper-case so `eur` and `EUR` never split into two totals. Clearing an outcome **does not delete the typed figure**. Every real change writes an `outcome_change` / `deal_value_change` activity entry; re-saving identical values logs nothing.
   - UI: a "Deal Outcome" card on `lead-detail.html` (select + value + 3-letter currency + a note that states exactly what is and isn't counted), and a new "07 // Outcomes & Won Revenue" section on `stats.html`. Export (`routers/export.py`) gained the four columns so won deals leave the tool with the rest of the data.
   - **Verified [TESTED]:** `backend/_test_deal_outcome.py` — **80/80 checks** against a *copy* of `leads.db` (real database never written): pre-migration state, migration adds 4 columns and leaves every existing row byte-for-byte identical with no invented outcomes, second run is a no-op, all validation refusals, storage/logging/clearing, per-currency stats, win rate 80.0 (not 4/198), gap counting, CSV/JSON export, and 7 helper-level currency-isolation checks. Plus `_check_ids.py` (every `getElementById` has a matching HTML id on both changed pages) and `_simulate_outcome_ui.py` (47 wiring assertions).
   - **Bugs found during testing, and what they really were:** (a) a "one lead short" stats count that turned out to be correct behaviour — the test had marked a **soft-deleted** lead, and stats correctly excludes those; the test was fixed, not the code. (b) One test regex was over-escaped and reported a false failure on the currency check; the source was correct.
   - Packaged as `deal-outcome-tracking.zip` with `INSTALL-deal-outcome-tracking.txt` beside it. **Requires the migration** (`python migrate_add_deal_outcome.py`) before restarting.
   - **[TESTED] 2026-11-15 — the JS was executed for real.** **Correction to earlier sections of this document: Node.js IS installed on the user's machine** (`C:\Program Files\nodejs\node.exe`, **v26.13.1**, plus npm). Every earlier statement that "Node.js is not installed on this machine" is **wrong** and should not be repeated without re-running `node --version`. Because of this, the long-outstanding simulated-browser test was finally written: `tests/test_outcome_ui.js` + `tests/fake_dom.js`, **54/54 checks**, run with `node tests/test_outcome_ui.js`. It loads the *real* `lead-detail.js` and `stats.js` into a fake DOM, renders a lead, clicks the real **Save Outcome** button, and inspects the actual request: outcome `"Won"`, value sent as the number `2450.5` (not a string), `"eur"` upper-cased to `"EUR"`; bad input confirmed to send nothing; the Stats page rendered from real-shaped data with EUR/USD/GBP confirmed **not** combined. `node --check` also parses all 7 frontend scripts cleanly.
   - **Two harness lessons worth keeping (both cost real debugging time):** (a) stub **`fetch`**, never inject a fake `Api` — `api.js` declares its own top-level `const Api`, so an injected object is silently overwritten and the real fetch then fails with a network error, which makes every button look inert for the wrong reason; (b) the lead id must live on **`window.location.search`** (that is where `lead-detail.js` reads it at the top), not merely be passed to `URLSearchParams`.
   - **Still NOT verified:** never installed or seen in the running app; the page was never loaded in a real browser against the live server; the exact `Intl.NumberFormat` rendered strings were never viewed on screen.
7. **DONE 2026-11-15 — `.gitignore` written, Git NOT installed.** `git --version` fails on the user's machine, so no repository exists yet and **nothing has been committed**. `.gitignore` is in the project root and excludes `leads.db` and every `*.db` variant (they hold API keys in plain text), `.env`, `venv/`, `__pycache__/`, and editor/OS noise. The delivery zips and `INSTALL-*.txt` notes are deliberately **kept** in version control. The user has the install command (`winget install --id Git.Git -e --source winget`).
8. **DONE 2026-11-15 — "keyless" wording cleared.** The only remaining occurrences were in `check_pagespeed_screenshot.py` (a printed label) and `test_pagespeed_messages.py` (an assertion string), both changed to plain wording, plus a stale "Google Places → LocationIQ" phrase in `migrate_add_locationiq_key.py`'s header. **Left alone on purpose:** the two occurrences in `config.py` and `modules/site_assessment.py`, which are correct — Google genuinely does have a shared quota for requests sent without a key, so removing the word there would make the error message less accurate.

9. **DONE 2026-11-18 — No-website refresh was doing two waits per lead (user reported it as too slow; not yet re-checked in the browser).** Only 3 live leads match `no_website`. Each Brave lookup slept `request_delay_seconds` (currently 2.5 s) inside `modules/website_lookup.py` *and* the batch loop treated a no-match "skipped" result as if it made no external call, so the loop also slept after every lead including the last. Measurement: a live Brave call took ~2.9 s; the artificial wait alone was 3 × 2.5 s = 7.5 s. Fix: `find_website()` no longer sleeps and no longer takes `request_delay`; `refresh_all_leads()` now counts no-match searches as real calls, sleeps once between them, never after the final one, and does not pace at all when no Brave key is configured. The Config delay still applies between calls. `test_refresh_all.py` 60/60 and `tests/test_refresh_ui.js` 43/43 pass. Immediate workaround if the user wants this batch to finish instantly: leave "Look up missing websites on the web" unchecked — all 3 leads are skipped without any network call.

10. **DONE 2026-11-25 — the browser was serving stale JavaScript** (`5c4a95d`): frontend files now answer `no-cache`, so an edit shows up on reload. Detail in 5.8.1.
11. **DONE 2026-11-25 — Worth Pitching list + rebuild proposal** (`dc6d349`, then narrowed by `9d8f45e`, `ffedd73`, `3e9272f`): the Ledger can now answer "which leads are worth emailing today?", and a lead with a measured defect gets a rebuild proposal that quotes only what was actually found. Detail in 5.8.2–5.8.6. **Requires `migrate_add_own_site_flag.py`, then `backfill_own_site.py`.**
12. **DONE 2026-11-25 — seven useless issue filters retired** (`62bab6f`), with a 400 for anything unknown. Detail in 5.8.3.
13. **DONE 2026-11-25 — a website that does not load is proven** (`1f40d97`): `site_offline` finding, filter in both panels, timeout left as "could not decide". Detail in 5.8.7.
14. **DONE 2026-11-25 — opt-out without a domain** (`63b8c51`): the `example.com` unsubscribe placeholder is gone; the footer says reply "stop". Detail in 5.8.8.
15. **DONE 2026-11-26 — Ledger sorts by pitch strength** (`2212189`), default `pitch_desc`. Detail in 5.8.9.
16. **DONE 2026-11-26 — 36 plain-language drafts kept as a re-runnable record** (`ae9e549`). Detail in 5.8.10.
17. **DONE 2026-11-28/29 — "Open in Gmail", new outreach wording, footer address** (section 5.8.11–5.8.12). Verified offline: `tests/test_email_link.js` 17/17, JS parses, footer matches `app_settings` exactly. **Not yet seen in the running browser.**
18. **DONE 2026-12-06 — the user's own check in the app**, for the items since 2026-11-25: the Ledger sorts by pitch strength (`pitch_desc`), a lead marked NOT THEIR SITE shows its reason on hover, the Site Offline filter returns leads whose sites are dead, and "Open in Gmail" opens a pre-filled Gmail compose tab. All verified by unit tests: `test_pitch_sort.py` 18/18, `test_own_site.py` 21/21, `test_site_offline.py` 18/18, `tests/test_email_link.js` 17/17.
19. **DONE 2026-12-06 — the simulated-browser run for the proposal page and `confirm()` paths:** `tests/test_proposal_page_ui.js` 36/36 checks pass, including: every element ID in `proposal-page.js` exists in HTML, eligibility rules (suppressed, unchecked, no defects, rebuild vs new_site), page loading and rendering, blocked states, new-site and rebuild proposal rendering, placeholder counting, back link, and print blocking logic.

Do not restart or rebuild anything that works.

---

## 10. Final verification

**Consistent with the reconstructed project:** every file, endpoint, table, setting and migration listed above was read or listed from the reconstructed source; all 51 files compile / pass syntax checks; every HTML page's IDs match its script.

**Could not be verified:** the user's real folder contents; whether each migration was run; screenshot display; Hunter results; vendor quotas and pricing (third-party sources only); any Claude gateway configuration (no record); exact dates (zip timestamps came from a clock that was itself reset).

**Not invented:** no requirement here is Claude's own preference — items marked "agreed" were accepted by the user in the conversation; items Claude proposed but the user did not approve are listed under 8.3 / 8.4.

---

## Appendix A — Delivery history (zips, oldest first)

`lead-gen-tool` (base project) → `locationiq-migration` → `website-status-fix` → `dashboard-fix` → `contact-enrichment-fix` → `add-countries` → `leads-improvements` → `leads-panel-v2` → `inspect-panel` → `phase-a-notes-bulkstatus` → `phase-b-activity` → `phase-c-followup` → `phase-d-screenshot` → `pagespeed-diagnostic` → `pagespeed-key-fix` → `accuracy-fix` → `fixes-guide` → `WIP-proposal-tools-NOT-INTEGRATED` (unfinished; not a patch) → `lead-detail-3-features` (2026-11-14; 7 files, the wired-in features).

**From 2026-11-24 onward there are no zips.** The user started working with direct file access, so every change from the "Worth Pitching" work onwards was edited in place and is recorded as a Git commit instead (see 5.8 for the commit list). The delivery history above ends at the last zip actually produced.

## Appendix B — Running the project (Windows)

```
cd backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
venv\Scripts\activate
uvicorn main:app --reload
```
Then open `http://127.0.0.1:8000`. First time: `py -3.11 -m venv venv`, `pip install -r requirements.txt`, copy `.env.example` to `.env`.

## Appendix C — Testing recipes that worked (recreate; the scripts were lost with the workspace)

- Compile: `python -m py_compile $(find backend -name '*.py')`; JS: `node -c` on each file.
- Asserted edits: when patching a file by script, assert each target string occurs exactly once.
- Network code: stub `httpx` and feed Google/LocationIQ-shaped JSON for every status.
- SSL: run local TLS servers with `openssl`-generated certificates (valid, untrusted, wrong host, expired via `openssl ca -startdate/-enddate`).
- Migrations: run the exact SQL against a fake SQLite database that has existing rows and indexes.
- UI: run the real page script in a small fake DOM that returns `null` for any ID missing from the HTML.
