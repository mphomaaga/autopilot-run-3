"""Africa/Johannesburg days, midnight to midnight. South Africa has no daylight saving."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Johannesburg")


def local_date(dt: datetime) -> date:
    """The Africa/Johannesburg calendar day a moment falls on."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("local_date needs a datetime with a time zone")
    return dt.astimezone(TZ).date()


def day_bounds(day: date) -> tuple[datetime, datetime]:
    """Start and end of a local day as UTC times. The start is included, the end is not."""
    start = datetime.combine(day, time(0, 0), tzinfo=TZ)
    end = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=TZ)
    return start.astimezone(UTC), end.astimezone(UTC)
