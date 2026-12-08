from datetime import UTC, date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.errors import ApiError
from app.models import Drink, LogEntry, User
from app.services.days import day_bounds, local_date


def _drink_for(db: DbSession, user: User, drink_id: int) -> Drink:
    """A catalogue drink or the user's own custom drink, else 404 `drink_not_found`."""
    drink = db.scalar(
        select(Drink).where(
            Drink.id == drink_id, or_(Drink.owner_id.is_(None), Drink.owner_id == user.id)
        )
    )
    if drink is None:
        raise ApiError(404, "drink_not_found", "That drink does not exist.")
    return drink


def _caffeine(drink: Drink, size_ml: int) -> float:
    return drink.caffeine_mg_per_100ml * size_ml / 100


def _own_entry(db: DbSession, user: User, entry_id: int, now: datetime) -> LogEntry:
    """The user's entry if it is from today or yesterday.

    404 `entry_not_found` if it is missing or another user's, then 409 `entry_locked`
    if it is older than yesterday.
    """
    entry = db.scalar(
        select(LogEntry).where(LogEntry.id == entry_id, LogEntry.user_id == user.id)
    )
    if entry is None:
        raise ApiError(404, "entry_not_found", "That entry does not exist.")
    yesterday = local_date(now) - timedelta(days=1)
    if local_date(entry.consumed_at) < yesterday:
        raise ApiError(
            409, "entry_locked", "You can only change drinks from today and yesterday."
        )
    return entry


def entry_out(entry: LogEntry, drink_name: str) -> dict:
    return {
        "id": entry.id,
        "drink_id": entry.drink_id,
        "drink_name": drink_name,
        "size_ml": entry.size_ml,
        "consumed_at": entry.consumed_at,
        "caffeine_mg": entry.caffeine_mg,
        "stars": entry.stars,
    }


def create_entry(
    db: DbSession,
    user: User,
    drink_id: int,
    size_ml: int,
    consumed_at: datetime | None,
    now: datetime,
) -> dict:
    drink = _drink_for(db, user, drink_id)
    when = now if consumed_at is None else consumed_at.astimezone(UTC)
    if when > now:
        raise ApiError(422, "time_in_future", "You can't log a drink for a time in the future.")
    if local_date(when) < local_date(now):
        raise ApiError(422, "not_today", "You can only log drinks for today.")
    entry = LogEntry(
        user_id=user.id,
        drink_id=drink.id,
        size_ml=size_ml,
        consumed_at=when,
        caffeine_mg=_caffeine(drink, size_ml),
        stars=None,
    )
    db.add(entry)
    db.commit()
    return entry_out(entry, drink.name)


def update_entry(
    db: DbSession,
    user: User,
    entry_id: int,
    drink_id: int,
    size_ml: int,
    consumed_at: datetime,
    now: datetime,
) -> dict:
    entry = _own_entry(db, user, entry_id, now)
    drink = _drink_for(db, user, drink_id)
    consumed_at = consumed_at.astimezone(UTC)
    if consumed_at > now:
        raise ApiError(422, "time_in_future", "You can't move a drink to a time in the future.")
    if local_date(consumed_at) != local_date(entry.consumed_at):
        raise ApiError(422, "day_changed", "A drink can't be moved to another day.")
    entry.drink_id = drink.id
    entry.size_ml = size_ml
    entry.consumed_at = consumed_at
    entry.caffeine_mg = _caffeine(drink, size_ml)
    db.commit()
    return entry_out(entry, drink.name)


def delete_entry(db: DbSession, user: User, entry_id: int, now: datetime) -> None:
    entry = _own_entry(db, user, entry_id, now)
    db.delete(entry)
    db.commit()


def rate_entry(db: DbSession, user: User, entry_id: int, stars: int, now: datetime) -> dict:
    entry = _own_entry(db, user, entry_id, now)
    entry.stars = stars
    db.commit()
    return entry_out(entry, db.get(Drink, entry.drink_id).name)


def _log_day(db: DbSession, user: User, day: date) -> dict:
    start, end = day_bounds(day)
    rows = db.execute(
        select(LogEntry, Drink.name)
        .join(Drink, Drink.id == LogEntry.drink_id)
        .where(
            LogEntry.user_id == user.id,
            LogEntry.consumed_at >= start,
            LogEntry.consumed_at < end,
        )
        .order_by(LogEntry.consumed_at.desc(), LogEntry.id.desc())
    ).all()
    entries = [entry_out(entry, name) for entry, name in rows]
    return {
        "date": day,
        "total_mg": sum(e["caffeine_mg"] for e in entries),
        "entries": entries,
    }


def list_entries(db: DbSession, user: User, now: datetime) -> dict:
    today = local_date(now)
    return {
        "today": _log_day(db, user, today),
        "yesterday": _log_day(db, user, today - timedelta(days=1)),
    }
