"""Tests for GET /api/estimate and GET /api/summary/week.

Entries are created directly in the database, not through the drinks endpoints.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Drink, LogEntry, User
from app.services.days import TZ


def at(h, m=0, day=10, s=0):
    """A moment on 2026-03-`day`, Africa/Johannesburg."""
    return datetime(2026, 3, day, h, m, s, tzinfo=TZ)


def iso(dt):
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture()
def add_entry(db):
    drink = Drink(owner_id=None, name="Test drink", caffeine_mg_per_100ml=40, preset_sizes_ml=[250])
    db.add(drink)
    db.commit()

    def add(username, consumed_at, mg):
        user = db.scalars(select(User).where(User.username == username)).one()
        db.add(
            LogEntry(
                user_id=user.id,
                drink_id=drink.id,
                size_ml=250,
                consumed_at=consumed_at,
                caffeine_mg=mg,
            )
        )
        db.commit()

    return add


@pytest.fixture()
def user(sign_up):
    return sign_up("thando")


def get_estimate(client):
    response = client.get("/api/estimate")
    assert response.status_code == 200, response.text
    return response.json()


def points_at(body, dt):
    return [p["mg"] for p in body["curve"]["points"] if p["at"] == iso(dt)]


# Sign-in


@pytest.mark.parametrize("path", ["/api/estimate", "/api/summary/week"])
def test_signed_out_is_401(make_client, path):
    response = make_client().get(path)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


# New user


def test_new_user_has_nothing_and_a_flat_curve(user, set_now):
    set_now(at(12))
    body = get_estimate(user)
    assert body["as_of"] == iso(at(12))
    assert body["current_mg"] == 0
    assert body["safe_to_sleep"] == {"is_safe_now": True, "at": None}
    assert body["today"] == {
        "date": "2026-03-10",
        "total_mg": 0,
        "limit_mg": 400,
        "limit_reached": False,
    }
    assert body["bedtime"] == {"time": "23:00", "at": iso(at(23)), "estimated_mg": 0}
    assert body["curve"]["start"] == iso(at(0))
    assert body["curve"]["end"] == iso(at(0, day=11))
    assert len(body["curve"]["points"]) == 97
    assert {p["mg"] for p in body["curve"]["points"]} == {0}


# Worked examples


def test_one_drink(user, add_entry, set_now):
    add_entry("thando", at(8), 160)
    set_now(at(8))
    body = get_estimate(user)
    assert body["current_mg"] == pytest.approx(160)
    assert body["safe_to_sleep"] == {"is_safe_now": False, "at": iso(at(16, 24))}
    assert body["today"]["total_mg"] == 160
    assert points_at(body, at(8)) == pytest.approx([0, 160])
    assert points_at(body, at(13)) == pytest.approx([80])
    assert points_at(body, at(18)) == pytest.approx([40])
    assert body["bedtime"]["estimated_mg"] == pytest.approx(160 * 0.5 ** (15 / 5))


def test_two_overlapping_drinks(user, add_entry, set_now):
    add_entry("thando", at(8), 80)
    add_entry("thando", at(13), 80)
    set_now(at(18))
    body = get_estimate(user)
    assert body["current_mg"] == pytest.approx(60)
    assert body["safe_to_sleep"]["at"] == iso(at(19, 19))
    assert body["today"]["total_mg"] == 160
    assert points_at(body, at(8)) == pytest.approx([0, 80])
    assert points_at(body, at(13)) == pytest.approx([40, 120])
    assert points_at(body, at(18)) == pytest.approx([60])


def test_drink_logged_in_the_past(user, add_entry, set_now):
    add_entry("thando", at(8), 100)
    set_now(at(13))
    body = get_estimate(user)
    assert body["current_mg"] == 50
    assert body["safe_to_sleep"] == {"is_safe_now": False, "at": iso(at(13))}


def test_drink_just_before_midnight(user, add_entry, set_now):
    add_entry("thando", at(23, 50, day=9), 100)
    set_now(at(0, 10))
    body = get_estimate(user)
    assert body["current_mg"] == pytest.approx(95.484, abs=0.001)
    assert body["curve"]["points"][0]["mg"] == pytest.approx(97.716, abs=0.001)
    assert body["today"]["total_mg"] == 0
    assert body["safe_to_sleep"]["at"] == iso(at(4, 50))
    week = user.get("/api/summary/week").json()["days"]
    assert week[-1] == {"date": "2026-03-10", "total_mg": 0}
    assert week[-2] == {"date": "2026-03-09", "total_mg": 100}


# Safe to sleep and the limit


def test_49_9_is_safe_now(user, add_entry, set_now):
    add_entry("thando", at(12), 49.9)
    set_now(at(12))
    body = get_estimate(user)
    assert body["safe_to_sleep"] == {"is_safe_now": True, "at": None}


def test_exactly_50_is_not_safe(user, add_entry, set_now):
    add_entry("thando", at(12), 50)
    set_now(at(12))
    assert get_estimate(user)["safe_to_sleep"] == {"is_safe_now": False, "at": iso(at(12))}


def test_odd_minute_now_gets_a_whole_minute(user, add_entry, set_now):
    add_entry("thando", at(8), 100)
    set_now(at(10, 7))
    assert get_estimate(user)["safe_to_sleep"]["at"] == iso(at(13))


def test_safe_to_sleep_on_a_later_day(user, add_entry, set_now):
    add_entry("thando", at(22), 800)
    set_now(at(22))
    assert get_estimate(user)["safe_to_sleep"]["at"] == iso(at(18, day=11))


@pytest.mark.parametrize(
    ("mg", "reached"), [(399.6, False), (399.99, False), (400, True), (500, True)]
)
def test_limit_reached_on_the_unrounded_total(user, add_entry, set_now, mg, reached):
    add_entry("thando", at(9), mg)
    set_now(at(12))
    today = get_estimate(user)["today"]
    assert today["total_mg"] == mg
    assert today["limit_reached"] is reached


def test_five_servings_of_80_mg_in_333_ml_reach_the_limit(user, add_entry, set_now):
    per_serving = (80 / 333 * 100) * 333 / 100
    for hour in range(7, 12):
        add_entry("thando", at(hour), per_serving)
    set_now(at(12))
    today = get_estimate(user)["today"]
    assert today["limit_reached"] is True


def test_yesterdays_drinks_count_for_the_estimate_not_todays_total(user, add_entry, set_now):
    add_entry("thando", at(20, day=9), 450)
    set_now(at(12))
    body = get_estimate(user)
    assert body["current_mg"] == pytest.approx(450 * 0.5 ** (16 / 5))
    assert body["today"]["total_mg"] == 0
    assert body["today"]["limit_reached"] is False


# Bedtime


@pytest.mark.parametrize(
    ("bedtime", "now", "marker", "end"),
    [
        ("23:00", at(23, 30), at(23), at(0, day=11)),
        ("00:30", at(0, 10), at(0, 30), at(0, day=11)),
        ("00:30", at(0, 30), at(0, 30, day=11), at(0, 30, day=11)),
        ("00:00", at(15), at(0, day=11), at(0, day=11)),
        ("11:59", at(12), at(11, 59, day=11), at(11, 59, day=11)),
    ],
)
def test_bedtime_marker_and_end_of_curve(user, set_now, bedtime, now, marker, end):
    assert user.put("/api/me/bedtime", json={"bedtime": bedtime}).status_code == 200
    set_now(now)
    body = get_estimate(user)
    assert body["bedtime"]["time"] == bedtime
    assert body["bedtime"]["at"] == iso(marker)
    assert body["curve"]["start"] == iso(at(0))
    assert body["curve"]["end"] == iso(end)
    assert body["curve"]["points"][-1]["at"] == iso(end)


def test_estimated_mg_is_the_estimate_at_the_future_bedtime(user, add_entry, set_now):
    add_entry("thando", at(8), 160)
    set_now(at(12))
    body = get_estimate(user)
    assert body["bedtime"]["estimated_mg"] == pytest.approx(160 * 0.5 ** (15 / 5))


def test_drinks_after_a_passed_bedtime_do_not_count_at_bedtime(user, add_entry, set_now):
    add_entry("thando", at(20), 100)
    add_entry("thando", at(23, 30), 100)
    set_now(at(23, 45))
    body = get_estimate(user)
    assert body["bedtime"]["at"] == iso(at(23))
    assert body["bedtime"]["estimated_mg"] == pytest.approx(100 * 0.5 ** (3 / 5))
    assert body["current_mg"] > body["bedtime"]["estimated_mg"]


def test_bedtime_tomorrow_that_is_not_on_a_15_minute_point(user, add_entry, set_now):
    assert user.put("/api/me/bedtime", json={"bedtime": "00:20"}).status_code == 200
    add_entry("thando", at(0, 5), 100)
    set_now(at(0, 20))
    body = get_estimate(user)
    assert body["bedtime"]["at"] == iso(at(0, 20, day=11))
    points = body["curve"]["points"]
    assert points[-1]["at"] == iso(at(0, 20, day=11))
    assert points[-2]["at"] == iso(at(0, 15, day=11))
    assert points[-1]["mg"] == pytest.approx(body["bedtime"]["estimated_mg"])
    assert body["bedtime"]["estimated_mg"] == pytest.approx(100 * 0.5 ** ((24 * 60 + 15) / 60 / 5))


# Curve


def test_curve_drink_between_two_points(user, add_entry, set_now):
    add_entry("thando", at(8, 7), 100)
    set_now(at(12))
    body = get_estimate(user)
    assert points_at(body, at(8, 7)) == pytest.approx([0, 100])
    assert len(body["curve"]["points"]) == 99
    times = [p["at"] for p in body["curve"]["points"]]
    assert times == sorted(times)


def test_curve_drink_exactly_on_a_point(user, add_entry, set_now):
    add_entry("thando", at(8, 15), 100)
    set_now(at(12))
    body = get_estimate(user)
    assert points_at(body, at(8, 15)) == pytest.approx([0, 100])
    assert len(body["curve"]["points"]) == 98


def test_curve_two_drinks_at_the_same_second(user, add_entry, set_now):
    add_entry("thando", at(9, 5, s=30), 30)
    add_entry("thando", at(9, 5, s=30), 70)
    set_now(at(12))
    body = get_estimate(user)
    assert points_at(body, at(9, 5, s=30)) == pytest.approx([0, 100])
    assert len(body["curve"]["points"]) == 99


def test_drinks_not_yet_had_are_not_assumed(user, add_entry, set_now):
    add_entry("thando", at(15), 100)
    set_now(at(12))
    body = get_estimate(user)
    assert body["current_mg"] == 0
    assert body["today"]["total_mg"] == 0


# Only the signed-in user's entries


def test_only_the_signed_in_users_entries_count(user, sign_up, add_entry, set_now):
    other = sign_up("sipho")
    add_entry("thando", at(9), 100)
    add_entry("sipho", at(10), 300)
    set_now(at(12))
    assert get_estimate(user)["today"]["total_mg"] == 100
    assert get_estimate(other)["today"]["total_mg"] == 300
    assert user.get("/api/summary/week").json()["days"][-1]["total_mg"] == 100
    assert other.get("/api/summary/week").json()["days"][-1]["total_mg"] == 300


# Week


def test_week_of_a_new_user_is_seven_zeros(user, set_now):
    set_now(at(12))
    days = user.get("/api/summary/week").json()["days"]
    assert [d["date"] for d in days] == [f"2026-03-{n:02d}" for n in range(4, 11)]
    assert all(d["total_mg"] == 0 for d in days)


def test_week_is_oldest_first_with_zero_for_empty_days(user, add_entry, set_now):
    add_entry("thando", at(9, day=4), 10)
    add_entry("thando", at(9, day=4), 5)
    add_entry("thando", at(9, day=7), 70)
    add_entry("thando", at(9), 100)
    set_now(at(12))
    days = user.get("/api/summary/week").json()["days"]
    assert [d["total_mg"] for d in days] == [15, 0, 0, 70, 0, 0, 100]
    assert days[0]["date"] == "2026-03-04"
    assert days[-1]["date"] == "2026-03-10"


def test_week_splits_days_at_local_midnight(user, add_entry, set_now):
    add_entry("thando", at(23, 59, day=8), 20)
    add_entry("thando", at(0, day=9), 30)
    set_now(at(12))
    totals = {d["date"]: d["total_mg"] for d in user.get("/api/summary/week").json()["days"]}
    assert totals["2026-03-08"] == 20
    assert totals["2026-03-09"] == 30


def test_week_leaves_out_a_drink_seven_days_ago(user, add_entry, set_now):
    add_entry("thando", at(23, 59, day=3), 90)
    add_entry("thando", at(0, day=4), 10)
    set_now(at(12))
    days = user.get("/api/summary/week").json()["days"]
    assert days[0] == {"date": "2026-03-04", "total_mg": 10}
    assert sum(d["total_mg"] for d in days) == 10


def test_week_works_at_the_end_of_the_day(user, add_entry, set_now):
    add_entry("thando", at(23, 59, s=59), 40)
    set_now(at(23, 59, s=59))
    days = user.get("/api/summary/week").json()["days"]
    assert days[-1] == {"date": "2026-03-10", "total_mg": 40}
