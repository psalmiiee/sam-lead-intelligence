from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from db.config_service import get_app_settings
from db.database import get_db, init_db
from routers import config, export, leads, stats

app = FastAPI(title="Lead Intelligence API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this before deploying anywhere public
    allow_methods=["*"],
    allow_headers=["*"],
)

# NOTE: export.router is registered BEFORE leads.router deliberately.
# leads.router has a GET /{lead_id} route; if leads.router were registered
# first, a request to GET /api/leads/export would be caught by that dynamic
# route (matching "export" as if it were a lead_id) before ever reaching
# export.router's more specific /export path. This bit us once already —
# don't reorder these two without re-checking that collision.
app.include_router(export.router)
app.include_router(leads.router)
app.include_router(config.router)
app.include_router(stats.router)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/status")
def status(db: Session = Depends(get_db)):
    """
    Lets the frontend show real 'not configured' banners instead of
    guessing. Reads the LIVE database-backed settings (same source the
    Config screen edits), not a static .env snapshot — so a key saved
    on the Config screen is reflected here immediately, no restart needed.
    """
    app_settings = get_app_settings(db)
    return {
        "discovery_configured": bool(app_settings.locationiq_api_key),
        "enrichment_configured": bool(app_settings.hunter_api_key),
        "pagespeed_configured": bool(app_settings.pagespeed_api_key),
        # A reply-to opt-out is a working opt-out, so a domain (and therefore
        # an unsubscribe URL) is not required to be compliant.
        "outreach_compliance_configured": bool(
            app_settings.sender_name and app_settings.sender_physical_address
        ),
        "default_countries": app_settings.target_countries,
        "default_industries": app_settings.target_industries,
    }


@app.middleware("http")
async def revalidate_frontend_files(request, call_next):
    """
    StaticFiles sends no Cache-Control at all, so the browser GUESSES how long
    to keep dashboard.js and the rest — and it guesses generously. After an
    edit it would keep running the old script, which looks exactly like the
    change was never made. "no-cache" does not stop caching: it makes the
    browser ask each time, and the ETag it sends back means an unchanged file
    still costs one tiny 304 instead of a re-download.
    """
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


# Serve the plain HTML/CSS/JS frontend from the same origin so there's no
# CORS friction during local development.
app.mount("/", StaticFiles(directory="../frontend", html=True), name="frontend")
