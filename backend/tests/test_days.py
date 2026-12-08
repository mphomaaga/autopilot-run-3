from datetime import UTC, date, datetime, timedelta

import pytest

from app.services.days import TZ, day_bounds, local_date


def utc(*args):
    return datetime(*args, tzinfo=UTC)


def test_tz_is_johannesburg():
    assert str(TZ) == "Africa/Johannesburg"


def test_day_bounds_is_22_00_utc_to_22_00_utc():
    start, end = day_bounds(date(2026, 3, 10))
    assert start == utc(2026, 3, 9, 22, 0)
    assert end == utc(2026, 3, 10, 22, 0)
    assert start.tzinfo is not None and start.utcoffset().total_seconds() == 0


def test_day_bounds_across_month_and_year_end():
    assert day_bounds(date(2026, 12, 31))[1] == utc(2026, 12, 31, 22, 0)
    assert day_bounds(date(2026, 2, 28))[1] == utc(2026, 2, 28, 22, 0)


def test_local_date_around_midnight():
    assert local_date(utc(2026, 3, 9, 21, 59, 59)) == date(2026, 3, 9)
    assert local_date(utc(2026, 3, 9, 22, 0, 0)) == date(2026, 3, 10)
    assert local_date(utc(2026, 3, 10, 21, 59, 59)) == date(2026, 3, 10)
    assert local_date(utc(2026, 3, 10, 22, 0, 0)) == date(2026, 3, 11)


def test_local_date_accepts_other_offsets():
    assert local_date(datetime.fromisoformat("2026-03-10T00:30:00+02:00")) == date(2026, 3, 10)
    assert local_date(datetime.fromisoformat("2026-03-09T23:30:00+00:00")) == date(2026, 3, 10)
    assert local_date(datetime.fromisoformat("2026-03-10T23:30:00-05:00")) == date(2026, 3, 11)


def test_local_date_needs_a_time_zone():
    with pytest.raises(ValueError):
        local_date(datetime(2026, 3, 10, 12, 0))


def test_start_is_included_and_end_is_not():
    start, end = day_bounds(date(2026, 3, 10))
    assert local_date(start) == date(2026, 3, 10)
    assert local_date(end) == date(2026, 3, 11)
    assert local_date(end - timedelta(seconds=1)) == date(2026, 3, 10)


def test_consecutive_days_share_a_boundary():
    _, end = day_bounds(date(2026, 3, 10))
    start, _ = day_bounds(date(2026, 3, 11))
    assert end == start
