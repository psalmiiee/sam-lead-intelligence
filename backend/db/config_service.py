"""
The single AppSettings row (id=1) is the live source of truth for every
setting the Config screen edits. On first-ever access, it's seeded from
.env (config.settings) so your existing .env values become the starting
point instead of being silently ignored — after that, .env is no longer
read for these fields; the database row is what the app actually uses.
"""
from sqlalchemy.orm import Session

from config import settings as env_settings
from db.database import commit_or_rollback
from db.models import AppSettings


def get_app_settings(db: Session) -> AppSettings:
    row = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if row is not None:
        return row

    row = AppSettings(
        id=1,
        google_places_api_key=env_settings.google_places_api_key,
        locationiq_api_key=env_settings.locationiq_api_key,
        pagespeed_api_key=env_settings.pagespeed_api_key,
        hunter_api_key=env_settings.hunter_api_key,
        sender_name=env_settings.sender_name or None,
        sender_physical_address=env_settings.sender_physical_address or None,
        unsubscribe_base_url=env_settings.unsubscribe_base_url or None,
        request_delay_seconds=env_settings.request_delay_seconds,
        target_countries=list(env_settings.default_countries),
        target_industries=list(env_settings.default_industries),
    )
    db.add(row)
    commit_or_rollback(db, "the first-run settings")
    db.refresh(row)
    return row


def mask_key(key: str | None) -> str | None:
    """'sk_abcdef123456' -> '••••••••3456'. None stays None (not-configured)."""
    if not key:
        return None
    visible = key[-4:] if len(key) > 4 else key
    return "•" * 8 + visible
