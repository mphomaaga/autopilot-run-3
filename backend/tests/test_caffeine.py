"""Unit tests for the pure caffeine maths, using the worked examples in docs/architecture.md."""

from datetime import date, datetime, timedelta

import pytest

from app.services import caffeine
from app.services.caffeine import Dose
from app.services.days import TZ, day_bounds


def at(h, m=0, day=10):
    """A moment on 2026-03-`day`, Africa/Johannesburg."""
    return datetime(2026, 3, day, h, m, tzinfo=TZ)


def hhmm(dt):
    return dt.astimezone(TZ).strftime("%H:%M")


# Worked examples


def test_one_drink():
    doses = [Dose(at(8), 160)]
    assert caffeine.amount_at(doses, at(8)) == pytest.approx(160)
    assert caffeine.amount_at(doses, at(13)) == pytest.approx(80)
    assert caffeine.amount_at(doses, at(18)) == pytest.approx(40)
    safe = caffeine.safe_to_sleep_at(caffeine.amount_at(doses, at(8)), at(8))
    assert safe == at(16, 24)


def test_two_overlapping_drinks():
    doses = [Dose(at(8), 80), Dose(at(13), 80)]
    assert caffeine.amount_at(doses, at(8)) == pytest.approx(80)
    assert caffeine.amount_at(doses, at(13)) == pytest.approx(120)
    assert caffeine.amount_at(doses, at(18)) == pytest.approx(60)
    safe = caffeine.safe_to_sleep_at(caffeine.amount_at(doses, at(18)), at(18))
    assert safe == at(19, 19)


def test_drink_logged_in_the_past():
    # Had at 08:00 and logged at 13:00: 50 mg at 13:00, not 100.
    doses = [Dose(at(8), 100)]
    now = at(13)
    current = caffeine.amount_at(doses, now)
    assert current == 50
    assert not caffeine.is_safe(current)
    assert caffeine.safe_to_sleep_at(current, now) == at(13)


def test_drink_just_before_midnight():
    doses = [Dose(at(23, 50, day=9), 100)]
    now = at(0, 10)
    current = caffeine.amount_at(doses, now)
    assert current == pytest.approx(95.484, abs=0.001)
    assert caffeine.amount_at(doses, at(0)) == pytest.approx(97.716, abs=0.001)
    assert caffeine.total_for_day(doses, date(2026, 3, 10)) == 0
    assert caffeine.total_for_day(doses, date(2026, 3, 9)) == 100
    assert caffeine.safe_to_sleep_at(current, now) == at(4, 50)


# Amount at a time


def test_drinks_after_t_count_for_nothing():
    doses = [Dose(at(10), 100)]
    assert caffeine.amount_at(doses, at(9)) == 0
    assert caffeine.amount_at(doses, at(10)) == 100


def test_sums_drinks_from_any_day():
    doses = [Dose(at(8, day=8), 100), Dose(at(8, day=9), 100), Dose(at(8), 100)]
    expected = 100 * (0.5 ** (48 / 5) + 0.5 ** (24 / 5) + 1)
    assert caffeine.amount_at(doses, at(8)) == pytest.approx(expected)


def test_no_drinks_is_zero():
    assert caffeine.amount_at([], at(8)) == 0


# Safe to sleep


def test_49_9_is_safe_now_and_exactly_50_is_not():
    assert caffeine.is_safe(49.9)
    assert caffeine.safe_to_sleep_at(49.9, at(12)) is None
    assert not caffeine.is_safe(50)
    assert caffeine.safe_to_sleep_at(50, at(12)) == at(12)


def test_odd_minute_now_still_gets_a_whole_minute_without_noise():
    doses = [Dose(at(8), 100)]
    now = at(10, 7)
    current = caffeine.amount_at(doses, now)
    assert caffeine.safe_to_sleep_at(current, now) == at(13)


def test_safe_to_sleep_rounds_up_to_the_minute():
    # 100 mg now: 5 hours to fall to 50 mg, plus a sliver to get below it.
    now = at(12) + timedelta(seconds=30)
    assert caffeine.safe_to_sleep_at(100, now) == at(17, 1)


def test_safe_to_sleep_can_be_on_a_later_day():
    at_time = caffeine.safe_to_sleep_at(800, at(22))
    assert at_time == at(22) + timedelta(hours=20)
    assert at_time.astimezone(TZ).date() == date(2026, 3, 11)


# Daily total and limit


def test_total_for_day_uses_local_midnight():
    doses = [Dose(at(23, 59, day=9), 10), Dose(at(0), 20), Dose(at(23, 59), 30), Dose(at(0, day=11), 40)]
    assert caffeine.total_for_day(doses, date(2026, 3, 10)) == 50
    assert caffeine.total_for_day(doses, date(2026, 3, 9)) == 10
    assert caffeine.total_for_day(doses, date(2026, 3, 11)) == 40


def test_yesterday_counts_towards_the_estimate_but_not_todays_total():
    doses = [Dose(at(20, day=9), 200)]
    assert caffeine.amount_at(doses, at(8)) > 0
    assert caffeine.total_for_day(doses, date(2026, 3, 10)) == 0


def test_limit_is_checked_on_the_unrounded_total():
    assert not caffeine.limit_reached(399.6)
    assert not caffeine.limit_reached(399.99)
    assert caffeine.limit_reached(400)
    assert caffeine.limit_reached(450)


def test_five_servings_of_80_mg_in_333_ml_reach_the_limit():
    per_serving = (80 / 333 * 100) * 333 / 100  # mg per 100 ml, then back to a serving
    doses = [Dose(at(8 + i), per_serving) for i in range(5)]
    total = caffeine.total_for_day(doses, date(2026, 3, 10))
    assert caffeine.limit_reached(total)
    assert not caffeine.limit_reached(total - 1e-3)


# Bedtime table


@pytest.mark.parametrize(
    ("bedtime", "now", "marker", "end"),
    [
        ("23:00", at(23, 30), at(23), at(0, day=11)),
        ("00:30", at(0, 10), at(0, 30), at(0, day=11)),
        ("00:30", at(0, 30), at(0, 30, day=11), at(0, 30, day=11)),
        ("00:00", at(15), at(0, day=11), at(0, day=11)),
        ("00:00", at(0), at(0, day=11), at(0, day=11)),
        ("00:00", at(23, 59), at(0, day=11), at(0, day=11)),
        ("11:59", at(12), at(11, 59, day=11), at(11, 59, day=11)),
        ("12:00", at(13), at(12), at(0, day=11)),
        ("11:59", at(11, 58), at(11, 59), at(0, day=11)),
    ],
)
def test_bedtime_marker_and_end_of_curve(bedtime, now, marker, end):
    marker_at = caffeine.bedtime_at(bedtime, now)
    assert marker_at == marker
    assert caffeine.curve_end(date(2026, 3, 10), marker_at) == end


# Curve


def test_curve_without_drinks_is_flat_with_a_point_every_15_minutes():
    start, end = day_bounds(date(2026, 3, 10))
    points = caffeine.curve([], start, end)
    assert len(points) == 97
    assert points[0].at == start
    assert points[-1].at == end
    assert all(p.mg == 0 for p in points)
    assert [b.at - a.at for a, b in zip(points, points[1:])] == [timedelta(minutes=15)] * 96


def test_curve_drink_between_two_points_adds_a_before_and_after_pair():
    start, end = day_bounds(date(2026, 3, 10))
    doses = [Dose(at(8, 7), 100)]
    points = caffeine.curve(doses, start, end)
    at_drink = [p for p in points if p.at == at(8, 7)]
    assert [p.mg for p in at_drink] == [0, 100]
    assert len(points) == 97 + 2
    assert [p.at for p in points] == sorted(p.at for p in points)
    after = next(p for p in points if p.at == at(8, 15))
    assert after.mg == pytest.approx(100 * 0.5 ** (8 / 60 / 5))


def test_curve_drink_exactly_on_a_point_has_two_points_there_not_three():
    start, end = day_bounds(date(2026, 3, 10))
    doses = [Dose(at(8, 15), 100), Dose(at(7), 50)]
    points = caffeine.curve(doses, start, end)
    at_drink = [p for p in points if p.at == at(8, 15)]
    assert len(at_drink) == 2
    assert at_drink[0].mg == pytest.approx(50 * 0.5 ** (75 / 60 / 5))
    assert at_drink[1].mg == pytest.approx(at_drink[0].mg + 100)
    assert len(points) == 97 + 2  # the grid, plus one extra point for each of the two drinks


def test_curve_two_drinks_at_the_same_second_share_one_pair():
    start, end = day_bounds(date(2026, 3, 10))
    doses = [Dose(at(9, 5), 30), Dose(at(9, 5), 70)]
    points = caffeine.curve(doses, start, end)
    at_drink = [p for p in points if p.at == at(9, 5)]
    assert [p.mg for p in at_drink] == [0, 100]


def test_curve_yesterdays_drinks_have_no_points_of_their_own():
    start, end = day_bounds(date(2026, 3, 10))
    doses = [Dose(at(23, 50, day=9), 100)]
    points = caffeine.curve(doses, start, end)
    assert len(points) == 97
    assert points[0].mg == pytest.approx(97.716, abs=0.001)


def test_curve_to_a_bedtime_tomorrow_not_on_a_15_minute_point():
    start, _ = day_bounds(date(2026, 3, 10))
    end = at(0, 20, day=11)
    points = caffeine.curve([], start, end)
    assert points[-1].at == end
    assert points[-2].at == at(0, 15, day=11)
    assert len(points) == 96 + 1 + 1 + 1  # 00:00 today .. 00:15 tomorrow, plus the end
    assert [p.at for p in points] == sorted({p.at for p in points})


def test_curve_ending_on_a_15_minute_point_has_it_once():
    start, _ = day_bounds(date(2026, 3, 10))
    end = at(0, 30, day=11)
    points = caffeine.curve([], start, end)
    assert [p.at for p in points].count(end) == 1
    assert len(points) == 99
