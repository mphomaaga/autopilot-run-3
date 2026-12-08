import asyncio
import logging
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import Drink, LogEntry, Session, User
from app.services import retention
from app.services.retention import purge, purge_forever, purge_once, retention_cutoff

NOW = datetime(2026, 3, 10, 10, 0, tzinfo=UTC)


def add_user(db):
    user = User(username="thando", username_key="thando", password_hash="x")
    drink = Drink(name="Tea", caffeine_mg_per_100ml=20, preset_sizes_ml=[250])
    db.add_all([user, drink])
    db.commit()
    return user, drink


def add_entry(db, user, drink, consumed_at, stars=None):
    entry = LogEntry(
        user_id=user.id,
        drink_id=drink.id,
        size_ml=250,
        consumed_at=consumed_at,
        caffeine_mg=50.0,
        stars=stars,
    )
    db.add(entry)
    db.commit()
    return entry.id


def test_cutoff_is_90_days_back():
    assert retention_cutoff(NOW) == NOW - timedelta(days=90)


def test_purge_deletes_entries_older_than_90_days_with_their_ratings(db):
    user, drink = add_user(db)
    old = add_entry(db, user, drink, NOW - timedelta(days=90, seconds=1), stars=5)
    exact = add_entry(db, user, drink, NOW - timedelta(days=90), stars=4)
    recent = add_entry(db, user, drink, NOW - timedelta(days=1), stars=3)
    assert purge(db, NOW) == (1, 0)
    remaining = {e.id: e.stars for e in db.scalars(select(LogEntry))}
    assert old not in remaining
    assert remaining == {exact: 4, recent: 3}


def test_purge_deletes_expired_sessions_only(db):
    user, _ = add_user(db)
    db.add_all(
        [
            Session(user_id=user.id, token_hash="a", expires_at=NOW - timedelta(seconds=1)),
            Session(user_id=user.id, token_hash="b", expires_at=NOW),
            Session(user_id=user.id, token_hash="c", expires_at=NOW + timedelta(seconds=1)),
        ]
    )
    db.commit()
    assert purge(db, NOW) == (0, 2)
    assert [s.token_hash for s in db.scalars(select(Session))] == ["c"]


def test_purge_on_an_empty_database(db):
    assert purge(db, NOW) == (0, 0)


def test_purge_once_uses_its_own_session(session_factory, db, set_now):
    user, drink = add_user(db)
    add_entry(db, user, drink, datetime(2020, 1, 1, tzinfo=UTC))
    purge_once(session_factory)
    db.expire_all()
    assert db.scalars(select(LogEntry)).all() == []


def test_purge_once_logs_a_failure_and_does_not_raise(caplog):
    def broken():
        raise RuntimeError("database is gone")

    with caplog.at_level(logging.ERROR, logger="app.services.retention"):
        purge_once(broken)
    assert any("Clean-up" in r.message and r.exc_info for r in caplog.records)


def test_purge_forever_keeps_going_after_a_failure(monkeypatch):
    calls = []

    def failing_purge_once():
        calls.append(1)
        raise RuntimeError("boom")

    def safe_purge_once():
        # The real purge_once never raises: it logs. The loop relies on that.
        try:
            failing_purge_once()
        except RuntimeError:
            pass

    monkeypatch.setattr(retention, "purge_once", safe_purge_once)

    async def run():
        task = asyncio.create_task(purge_forever(interval=0.01))
        await asyncio.sleep(0.15)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    asyncio.run(run())
    assert len(calls) >= 2


def test_app_purges_at_startup_and_survives_a_failing_purge(
    session_factory, db, monkeypatch, caplog
):
    from app.main import app

    user, drink = add_user(db)
    add_entry(db, user, drink, datetime(2020, 1, 1, tzinfo=UTC))
    monkeypatch.setattr(retention.app_db, "SessionLocal", session_factory)
    with TestClient(app):
        # The startup purge runs in a background thread.
        for _ in range(100):
            db.expire_all()
            if not db.scalars(select(LogEntry)).all():
                break
            asyncio.run(asyncio.sleep(0.02))
        assert db.scalars(select(LogEntry)).all() == []

    def broken():
        raise RuntimeError("database is gone")

    monkeypatch.setattr(retention.app_db, "SessionLocal", broken)
    with caplog.at_level(logging.ERROR, logger="app.services.retention"):
        with TestClient(app) as client:
            for _ in range(100):
                if any("Clean-up" in r.message for r in caplog.records):
                    break
                asyncio.run(asyncio.sleep(0.02))
            assert client.get("/api/health").status_code == 200
    assert any("Clean-up" in r.message for r in caplog.records)
