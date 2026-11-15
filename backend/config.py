"""
Central configuration. Every external integration is optional at import time —
the app must start with zero keys configured and report accurate "not
configured" states, rather than fail or fall back to fake data.

NOTE: as of the LocationIQ migration, discovery/enrichment/outreach settings
below are only used to SEED the database-backed AppSettings row on first
run (see db/config_service.py) — after that, the Config screen is the live
source of truth, not this file/.env.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Discovery (legacy Google Places — kept only so old .env files don't
    # error on load; no longer used to seed anything post-LocationIQ switch)
    google_places_api_key: str | None = None

    # Discovery (current)
    locationiq_api_key: str | None = None

    # Website assessment
    # A PageSpeed key is required in practice: Google's shared keyless quota
    # returns HTTP 429 almost immediately (confirmed against the live API).
    pagespeed_api_key: str | None = None

    # Enrichment
    hunter_api_key: str | None = None

    # Outreach / compliance — required for any generated email to be legal
    sender_name: str = ""
    sender_physical_address: str = ""  # CAN-SPAM requires a real postal address in commercial email
    unsubscribe_base_url: str = ""      # e.g. https://yourdomain.com/unsubscribe

    # Rate limiting (seconds between outbound requests to any single external host)
    request_delay_seconds: float = 1.5

    # Default scan scope
    default_countries: list[str] = ["US", "NL"]
    default_industries: list[str] = [
        "retail",
        "professional services",
        "hospitality",
        "healthcare",
        "automotive",
    ]

    database_url: str = "sqlite:///./leads.db"


settings = Settings()
