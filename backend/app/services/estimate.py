"""The home screen's estimate and the 7-day summary, for one user."""

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.models import LogEntry, User
from app.services import caffeine
from app.services.caffeine import Dose
from app.services.days import day_bounds, local_date


def _doses(db: DbSession, user: User, since: datetime | None, until: datetime) -> list[Dose]:
    """The user's drinks had before `until` (and from `since`, if given), as doses."""
    query = select(LogEntry).where(LogEntry.user_id == user.id, LogEntry.consumed_at < until)
    if since is not None:
        query = query.where(LogEntry.consumed_at >= since)
    return [Dose(e.consumed_at, e.caffeine_mg) for e in db.scalars(query)]


def build_estimate(db: DbSession, user: User, now: datetime) -> dict:
    today = local_date(now)
    # Nothing here assumes a drink that hasn't been logged: only drinks had up to now count.
    doses = _doses(db, user, None, now + timedelta(seconds=1))

    current = caffeine.amount_at(doses, now)
    safe_at = caffeine.safe_to_sleep_at(current, now)
    total = caffeine.total_for_day(doses, today)

    bedtime = caffeine.bedtime_at(user.bedtime, now)
    start = day_bounds(today)[0]
    end = caffeine.curve_end(today, bedtime)

    return {
        "as_of": now,
        "current_mg": current,
        "safe_to_sleep": {"is_safe_now": safe_at is None, "at": safe_at},
        "today": {
            "date": today,
            "total_mg": total,
            "limit_mg": caffeine.DAILY_LIMIT_MG,
            "limit_reached": caffeine.limit_reached(total),
        },
        "bedtime": {
            "time": user.bedtime,
            "at": bedtime,
            "estimated_mg": caffeine.amount_at(doses, bedtime),
        },
        "curve": {
            "start": start,
            "end": end,
            "points": [{"at": p.at, "mg": p.mg} for p in caffeine.curve(doses, start, end)],
        },
    }


def build_week(db: DbSession, user: User, now: datetime) -> dict:
    """Today and the 6 days before it, oldest first."""
    today = local_date(now)
    days: list[date] = [today - timedelta(days=n) for n in range(6, -1, -1)]
    first_start = day_bounds(days[0])[0]
    last_end = day_bounds(today)[1]
    doses = _doses(db, user, first_start, last_end)
    totals = caffeine.daily_totals(doses, days)
    return {"days": [{"date": d, "total_mg": t} for d, t in zip(days, totals, strict=True)]}
