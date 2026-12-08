"""The caffeine maths. Pure functions: no database, no clock.

See "Caffeine maths" in `docs/architecture.md`.
"""

import math
from datetime import UTC, date, datetime, time, timedelta
from typing import NamedTuple

from app.services.days import TZ, day_bounds

HALF_LIFE_HOURS = 5.0
SAFE_BELOW_MG = 50.0
DAILY_LIMIT_MG = 400
LIMIT_TOLERANCE = 1e-6
CURVE_STEP = timedelta(minutes=15)


class Dose(NamedTuple):
    """Caffeine had at a moment."""

    at: datetime
    mg: float


class CurvePoint(NamedTuple):
    at: datetime
    mg: float


def _decayed(dose: Dose, t: datetime) -> float:
    hours = (t - dose.at).total_seconds() / 3600
    return dose.mg * 0.5 ** (hours / HALF_LIFE_HOURS)


def amount_at(doses: list[Dose], t: datetime) -> float:
    """Caffeine in the body at `t`: the decayed sum of drinks had at or before `t`."""
    return sum(_decayed(d, t) for d in doses if d.at <= t)


def amount_before(doses: list[Dose], t: datetime) -> float:
    """Like `amount_at`, but leaves out drinks had exactly at `t`."""
    return sum(_decayed(d, t) for d in doses if d.at < t)


def is_safe(current_mg: float) -> bool:
    """Safe to sleep when below 50 mg. Exactly 50 isn't below. Unrounded."""
    return current_mg < SAFE_BELOW_MG


def safe_to_sleep_at(current_mg: float, now: datetime) -> datetime | None:
    """None when safe now. Otherwise when the estimate falls below 50 mg.

    Rounded to the nearest second first (to drop floating-point noise), then up to a
    whole minute.
    """
    if is_safe(current_mg):
        return None
    hours = HALF_LIFE_HOURS * math.log2(current_mg / SAFE_BELOW_MG)
    at = now + timedelta(seconds=round(hours * 3600))
    if at.second or at.microsecond:
        at = at.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return at.astimezone(UTC)


def total_for_day(doses: list[Dose], day: date) -> float:
    """Caffeine had on a local day. It doesn't decay."""
    start, end = day_bounds(day)
    return sum(d.mg for d in doses if start <= d.at < end)


def limit_reached(total_mg: float) -> bool:
    """True at 400 mg or more, checked on the unrounded total with a tiny tolerance."""
    return total_mg >= DAILY_LIMIT_MG - LIMIT_TOLERANCE


def bedtime_at(bedtime: str, now: datetime) -> datetime:
    """The bedtime the marker shows, for a bedtime "HH:MM" (Africa/Johannesburg).

    12:00 to 23:59 is on today's date, even when it has passed. 00:00 to 11:59 is on
    today's date if that is later than now, otherwise on tomorrow's.
    """
    hour, minute = (int(part) for part in bedtime.split(":"))
    today = now.astimezone(TZ).date()
    at = datetime.combine(today, time(hour, minute), tzinfo=TZ)
    if hour < 12 and at <= now:
        at = datetime.combine(today + timedelta(days=1), time(hour, minute), tzinfo=TZ)
    return at.astimezone(UTC)


def curve_end(today: date, bedtime: datetime) -> datetime:
    """24:00 today, or the bedtime if that is later."""
    midnight = day_bounds(today)[1]
    return max(midnight, bedtime)


def curve(doses: list[Dose], start: datetime, end: datetime) -> list[CurvePoint]:
    """Points from `start` to `end`, in time order.

    One point every 15 minutes from `start`, one at `end`, and two at each time a drink was
    had: first the estimate just before it, then the estimate with it. A time never has
    more than those two.
    """
    times: set[datetime] = {end}
    t = start
    while t <= end:
        times.add(t)
        t += CURVE_STEP
    drink_times = {d.at for d in doses if start <= d.at <= end}
    times |= drink_times

    points: list[CurvePoint] = []
    for t in sorted(times):
        if t in drink_times:
            points.append(CurvePoint(t, amount_before(doses, t)))
        points.append(CurvePoint(t, amount_at(doses, t)))
    return points


def daily_totals(doses: list[Dose], days: list[date]) -> list[float]:
    """The total had on each of the given local days (0 for a day without drinks)."""
    return [total_for_day(doses, day) for day in days]
