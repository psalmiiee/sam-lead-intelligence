import sqlite3
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from config import settings as env_settings
from db.config_service import get_app_settings, mask_key
from db.database import commit_or_rollback, get_db
from db.models import SuppressionEntry
from schemas import ConfigOut, ConfigUpdate

router = APIRouter(prefix="/api/config", tags=["config"])

# How many backups to keep. Older ones are deleted, newest kept, so a
# forgotten backup habit can't slowly fill the disk.
BACKUPS_TO_KEEP = 10


def _get_settings_or_explain(db: Session):
    """
    get_app_settings(), with a readable error instead of a raw 500 when the
    database is missing a column a migration was supposed to add. init_db()
    only creates missing TABLES, never missing columns, so an un-run migration
    otherwise surfaces as an unreadable SQLAlchemy traceback.
    """
    from sqlalchemy.exc import OperationalError as SaOperationalError

    try:
        return get_app_settings(db)
    except SaOperationalError as exc:
        message = str(exc.orig) if exc.orig else str(exc)
        if "no such column" in message:
            detail = (
                f"The database is missing a column ({message}). This usually means a migration "
                "has not been run yet. Stop the server, run the relevant migrate_*.py script "
                "from the backend folder, then start the server again."
            )
        else:
            detail = f"Could not read the settings from the database: {message}"
        raise HTTPException(status_code=500, detail=detail)


def _to_out(row) -> ConfigOut:
    return ConfigOut(
        locationiq_key_masked=mask_key(row.locationiq_api_key),
        pagespeed_key_masked=mask_key(row.pagespeed_api_key),
        hunter_key_masked=mask_key(row.hunter_api_key),
        brave_search_key_masked=mask_key(row.brave_search_api_key),
        locationiq_configured=bool(row.locationiq_api_key),
        pagespeed_configured=bool(row.pagespeed_api_key),
        hunter_configured=bool(row.hunter_api_key),
        brave_search_configured=bool(row.brave_search_api_key),
        sender_name=row.sender_name,
        business_name=row.business_name,
        sender_physical_address=row.sender_physical_address,
        unsubscribe_base_url=row.unsubscribe_base_url,
        contact_email=row.contact_email,
        outreach_compliance_configured=bool(
            row.sender_name and row.sender_physical_address and row.unsubscribe_base_url
        ),
        request_delay_seconds=row.request_delay_seconds,
        target_countries=row.target_countries or [],
        target_industries=row.target_industries or [],
        follow_up_reminder_days=row.follow_up_reminder_days,
        score_no_website=row.score_no_website,
        score_low_performance=row.score_low_performance,
        score_mobile_fail=row.score_mobile_fail,
        score_no_ssl=row.score_no_ssl,
        updated_at=row.updated_at,
    )


@router.get("", response_model=ConfigOut)
def read_config(db: Session = Depends(get_db)):
    row = _get_settings_or_explain(db)
    return _to_out(row)


@router.patch("", response_model=ConfigOut)
def update_config(payload: ConfigUpdate, db: Session = Depends(get_db)):
    row = _get_settings_or_explain(db)
    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if field.endswith("_api_key"):
            # An empty string means "field left blank in the form" — never
            # let that silently blank out a previously-saved key. Only a
            # genuinely new, non-empty value replaces one.
            if value:
                setattr(row, field, value)
        else:
            setattr(row, field, value)

    row.updated_at = datetime.utcnow()
    commit_or_rollback(db, "the settings")
    db.refresh(row)
    return _to_out(row)


@router.post("/backup")
def backup_database(db: Session = Depends(get_db)):
    """
    Copies leads.db to backups/leads-YYYYMMDD-HHMMSS.db next to it.

    Uses SQLite's own backup API rather than a file copy: the file may be
    open with a write in progress, and a plain copy of an open SQLite file
    can be a torn, unopenable snapshot. The online backup API produces a
    consistent copy even while the app is running.
    """
    if not env_settings.database_url.startswith("sqlite"):
        raise HTTPException(
            status_code=400,
            detail="Backup is only available for the SQLite database this app uses. "
            "DATABASE_URL points somewhere else.",
        )

    db_path = Path(env_settings.database_url.replace("sqlite:///", "")).resolve()
    if not db_path.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Could not find the database file at {db_path}. Nothing was backed up.",
        )

    backup_dir = db_path.parent / "backups"
    try:
        backup_dir.mkdir(exist_ok=True)
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not create the backups folder next to the database: {exc}",
        )

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{db_path.stem}-{stamp}.db"
    # Two backups in the same second would otherwise overwrite each other and
    # the retention count below would silently see only one file.
    n = 2
    while target.exists():
        target = backup_dir / f"{db_path.stem}-{stamp}-{n}.db"
        n += 1

    # Resolve the live connection to the same database file the app uses.
    try:
        src = db.connection().connection.driver_connection
        with src:
            dst = sqlite3.connect(str(target))
            try:
                src.backup(dst)
            finally:
                dst.close()
    except Exception as exc:  # noqa: BLE001 — surfaced to the user as a real failure
        raise HTTPException(
            status_code=500,
            detail=f"Backup failed: {exc}. The app's database was not changed.",
        )

    size = target.stat().st_size

    # Keep only the newest BACKUPS_TO_KEEP files, deleting the oldest first.
    kept = sorted(backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for old in kept[BACKUPS_TO_KEEP:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            pass

    return {
        "file": target.name,
        "folder": str(backup_dir),
        "size_bytes": size,
        "older_removed": removed,
    }


@router.get("/backups")
def list_backups():
    """What backups exist on disk, newest first. Never invents entries."""
    if not env_settings.database_url.startswith("sqlite"):
        return {"backups": []}

    db_path = Path(env_settings.database_url.replace("sqlite:///", "")).resolve()
    backup_dir = db_path.parent / "backups"
    if not backup_dir.exists():
        return {"backups": []}

    files = sorted(backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {
        "backups": [
            {
                "file": f.name,
                "size_bytes": f.stat().st_size,
                "created": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
            }
            for f in files
        ]
    }


@router.delete("/suppression-list")
def clear_suppression_list(db: Session = Depends(get_db)):
    count = db.query(SuppressionEntry).count()
    db.query(SuppressionEntry).delete()
    commit_or_rollback(db, "the suppression list")
    return {"cleared": count}
