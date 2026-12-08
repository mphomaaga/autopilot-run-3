"""Favourites: the top 5 by average stars and the most-logged drink, over the last 90 days."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models import Drink, LogEntry
from app.services.retention import retention_cutoff

TOP_SIZE = 5
MIN_RATINGS = 3


@dataclass(frozen=True)
class TopDrink:
    drink_name: str
    average_stars: float


@dataclass(frozen=True)
class MostLogged:
    drink_name: str
    count: int


def top_five(db: DbSession, user_id: int, now: datetime) -> list[TopDrink]:
    """Up to 5 drinks with at least 3 ratings from this user, best first.

    Ranked by average stars (unrounded), then more ratings, then name A to Z ignoring
    case, then drink id. Unrated entries and entries past the 90-day cutoff don't count.
    """
    rows = db.execute(
        select(
            Drink.id,
            Drink.name,
            func.sum(LogEntry.stars),
            func.count(LogEntry.stars),
        )
        .join(Drink, Drink.id == LogEntry.drink_id)
        .where(
            LogEntry.user_id == user_id,
            LogEntry.stars.is_not(None),
            LogEntry.consumed_at >= retention_cutoff(now),
        )
        .group_by(Drink.id, Drink.name)
    ).all()
    ranked = [
        (drink_id, name, total / count, count)
        for drink_id, name, total, count in rows
        if count >= MIN_RATINGS
    ]
    ranked.sort(key=lambda r: (-r[2], -r[3], r[1].lower(), r[0]))
    return [TopDrink(drink_name=name, average_stars=avg) for _, name, avg, _ in ranked[:TOP_SIZE]]


def most_logged(db: DbSession, user_id: int, now: datetime) -> MostLogged | None:
    """The drink with the most entries (rated or not) in the last 90 days, or None.

    A tie goes to the drink had most recently, then to the highest drink id.
    """
    rows = db.execute(
        select(
            Drink.id,
            Drink.name,
            func.count(LogEntry.id),
            func.max(LogEntry.consumed_at),
        )
        .join(Drink, Drink.id == LogEntry.drink_id)
        .where(
            LogEntry.user_id == user_id,
            LogEntry.consumed_at >= retention_cutoff(now),
        )
        .group_by(Drink.id, Drink.name)
    ).all()
    if not rows:
        return None
    _, name, count, _ = max(rows, key=lambda r: (r[2], r[3], r[0]))
    return MostLogged(drink_name=name, count=count)
