# Lead Intelligence Tool

A local lead-generation and outreach-drafting tool: finds real small/mid-sized
businesses with no website or a weak one, **proves it with real checks**, and
prepares outreach emails and proposals. Backend is Python (FastAPI); frontend
is plain HTML/CSS/JS — no build step, no framework.

Runs on your own computer at `http://127.0.0.1:8000`. One user, no login.
See `PROJECT_HANDOFF.md` for the full history and `CLAUDE.md` for the rules.

## What's real vs. what needs your keys

This was built to never fake data. Concretely:

| Feature | Works without any key? | What it needs |
|---|---|---|
| View/filter/export existing leads | Yes | — |
| Discover new leads | **No** | `LOCATIONIQ_API_KEY` |
| Website performance/mobile scoring and screenshot | **No, in practice** | `PAGESPEED_API_KEY` — Google's shared keyless quota is almost always exhausted (HTTP 429) |
| SSL / viewport checks | Yes | — |
| Email discovery | No | `HUNTER_API_KEY` |
| Decision-maker names | Manual only, always | LinkedIn scraping is intentionally **not** implemented — see below |
| Draft outreach email | No | `SENDER_NAME`, `SENDER_PHYSICAL_ADDRESS`, `UNSUBSCRIBE_BASE_URL` (CAN-SPAM / GDPR) |

If a key is missing, the relevant action returns a clear error (HTTP 412) and
the page shows an honest "not configured" state — it never produces plausible
fake data instead.

**Three-state website status.** `has_website` is `True` (assessed), `False`
(a human confirmed there is none), or `None` (**not yet checked**). "Not
checked" is never displayed, scored or written about as "no website".

## Why no LinkedIn or Yellow Pages scraping

Both prohibit automated scraping. Instead the tool builds a LinkedIn
people-search link per lead so you can look the person up yourself, and a
Google web/maps search link so you can check for a website by hand. Don't
"fix" this by adding a scraper.

## Why LocationIQ instead of Google Places

Google Places (New) now requires paid billing. LocationIQ serves
OpenStreetMap data and works on a free tier without a card. Swap
`backend/modules/discovery.py` if you have another provider — the rest of the
pipeline (assessment → scoring → enrichment) doesn't care where a lead came
from. Google Places was removed and must not be reintroduced.

**Trade-off:** OpenStreetMap reports a website, phone or social link only when
a volunteer has added it. Some city/industry combinations therefore return few
leads after the contact-info filter. That's a property of the data, not a bug.

## Setup (Windows)

```bash
cd backend
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --reload
```

Use **Python 3.11**. Python 3.14 fails to install `pydantic-core`
(no prebuilt wheel). Every new PowerShell window needs
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` before
`venv\Scripts\activate`.

Open **http://127.0.0.1:8000** — FastAPI serves the frontend from
`../frontend`, so there is no separate frontend server.

`.env` only seeds the database-backed settings on first run. After that,
everything (keys included) is edited live on the **Config** screen. `leads.db`
is created automatically on first run, and migrations under `backend/` must be
run by hand — they are not automatic.

## Compliance notes (read before sending anything)

- **GDPR (Netherlands leads):** storing a named individual's contact info
  needs a lawful basis. Legitimate interest is generally workable for B2B
  outreach, but every email must carry a working one-click opt-out — the
  `UNSUBSCRIBE_BASE_URL` you configure needs to actually suppress future
  contact.
- **CAN-SPAM (US leads):** commercial email needs your real physical
  business address and an unsubscribe mechanism. Both are in every generated
  draft's footer — don't strip them out.
- **Rate limiting:** every external call sleeps `REQUEST_DELAY_SECONDS`
  between requests. Don't remove this to "go faster" — it keeps the tool from
  getting your IP blocked or breaching a provider's terms.
- **Suppression list:** the suppress action adds a lead's known emails to a
  do-not-contact table and blocks future drafts for that lead.
- **The tool never sends email.** Drafts only; the "Open in Email App" button
  just opens a compose window.

## Detection, never repair

The tool reports problems on prospects' websites. It does **not** modify them,
and no automatic repair has been authorised. "Recommended Fixes" on the lead
page is guidance for you, not something the tool performs.

## Project structure

```
backend/
  main.py                  FastAPI app, router order, static serving
  config.py                .env seed values, all keys optional
  schemas.py               Pydantic request/response models
  db/                      engine, models, settings service
  modules/                 discovery, site_assessment, scoring, enrichment, outreach
  routers/                 leads, export, config, stats
  migrate_*.py             one-time, idempotent SQLite migrations

frontend/
  index.html               Leads ledger
  lead-detail.html         One lead: assessment, fixes, outreach, proposal link
  proposal.html            Client-facing proposal (no-website businesses)
  report.html              Client-facing printable audit report
  inspect.html / stats.html / config.html
  css/styles.css           app theme (dark) — never replace, append only
  css/report.css           report theme (light) — never replace, append only
  css/proposal.css         proposal theme (separate stylesheet)
```

## Note on testing

Live calls to LocationIQ, PageSpeed and Hunter cannot be exercised in a build
sandbox. Offline tests exist for the parts that can be:
`backend/test_pagespeed_messages.py` (failure messages, stubbed responses).
Everything else is verified by compiling, checking the frontend's element ids
against its HTML, and running the real thing locally with real keys.
