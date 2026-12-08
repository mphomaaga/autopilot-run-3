"""90-day retention: delete old log entries (and their ratings) and expired sessions."""

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session as DbSession

from app import db as app_db
from app.clock import get_now
from app.models import LogEntry, Session

logger = logging.getLogger(__name__)

RETENTION = timedelta(days=90)
PURGE_INTERVAL_SECONDS = 3600


def retention_cutoff(now: datetime) -> datetime:
    return now - RETENTION


def purge(db: DbSession, now: datetime) -> tuple[int, int]:
    """Delete entries older than the cutoff and sessions that have expired.

    An entry exactly 90 days old stays. A session is valid while now is before
    its `expires_at`. Returns (entries deleted, sessions deleted).
    """
    entries = db.execute(
        delete(LogEntry).where(LogEntry.consumed_at < retention_cutoff(now))
    ).rowcount
    sessions = db.execute(delete(Session).where(Session.expires_at <= now)).rowcount
    db.commit()
    return entries, sessions


def purge_once(session_factory: Callable[[], DbSession] | None = None) -> None:
    """Run `purge` in its own database session. An error is logged and never raised."""
    try:
        factory = session_factory or app_db.SessionLocal
        with factory() as db:
            purge(db, get_now())
    except Exception:
        logger.exception("Clean-up of old data failed")


async def purge_forever(interval: float = PURGE_INTERVAL_SECONDS) -> None:
    """Purge at startup and then every `interval` seconds, until cancelled."""
    while True:
        await asyncio.to_thread(purge_once)
        await asyncio.sleep(interval)
