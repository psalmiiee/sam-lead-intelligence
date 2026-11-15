from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from db import models  # noqa: F401 — ensure models are registered before create_all
    Base.metadata.create_all(bind=engine)


def commit_or_rollback(db, what: str):
    """
    Commit everything staged on this session; if that fails, undo ALL of it
    and raise a readable HTTP 500.

    Why this exists: several endpoints stage many changes before committing —
    Re-run Assessment rewrites the score, the issues, the screenshot, an
    activity entry and possibly a decision-maker's email. If the commit fails
    partway, nothing here has been written yet, so rolling back leaves the
    lead exactly as it was; without it the session is left holding a broken,
    half-staged state and the next request can persist part of it.
    """
    from fastapi import HTTPException

    try:
        db.commit()
    except Exception as exc:  # noqa: BLE001 — any failure must roll back, not leak
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=(
                f"Could not save {what}. Nothing was changed, so your existing data is intact — "
                f"try again. ({type(exc).__name__}: {exc})"
            ),
        ) from exc
