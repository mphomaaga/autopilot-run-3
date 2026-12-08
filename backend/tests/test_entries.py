from datetime import datetime

import pytest
from sqlalchemy import select

from app.models import Drink, LogEntry
from app.seed import seed_catalogue
from app.services.days import TZ


def at(day, hour, minute=0, second=0):
    """An Africa/Johannesburg time on March `day` 2026, as an ISO string with +02:00."""
    return datetime(2026, 3, day, hour, minute, second, tzinfo=TZ).isoformat()


def when(day, hour, minute=0, second=0):
    return datetime(2026, 3, day, hour, minute, second, tzinfo=TZ)


@pytest.fixture()
def drink_ids(db):
    seed_catalogue(db)
    db.commit()
    return {d.name: d.id for d in db.scalars(select(Drink))}


@pytest.fixture()
def red_bull(drink_ids):
    return drink_ids["Red Bull"]


@pytest.fixture()
def coke(drink_ids):
    return drink_ids["Coke"]


def code_of(response):
    body = response.json()
    assert set(body) == {"error"}
    return body["error"]["code"]


def log(client, drink_id, size_ml=250, consumed_at=None):
    body = {"drink_id": drink_id, "size_ml": size_ml}
    if consumed_at is not None:
        body["consumed_at"] = consumed_at
    return client.post("/api/entries", json=body)


def edit_body(drink_id, size_ml=250, consumed_at=None):
    return {"drink_id": drink_id, "size_ml": size_ml, "consumed_at": consumed_at}


# Login and shape


def test_every_endpoint_needs_login(make_client):
    client = make_client()
    body = {"drink_id": 1, "size_ml": 250, "consumed_at": at(10, 8)}
    for response in (
        client.get("/api/entries"),
        client.post("/api/entries", json=body),
        client.put("/api/entries/1", json=body),
        client.delete("/api/entries/1"),
        client.put("/api/entries/1/rating", json={"stars": 3}),
        client.post("/api/entries", content=b"not json"),
    ):
        assert response.status_code == 401
        assert code_of(response) == "not_authenticated"


# Logging


def test_log_computes_caffeine_from_size(sign_up, red_bull):
    client = sign_up("thando")
    small = log(client, red_bull, 250)
    assert small.status_code == 201
    body = small.json()
    assert body == {
        "id": body["id"],
        "drink_id": red_bull,
        "drink_name": "Red Bull",
        "size_ml": 250,
        "consumed_at": "2026-03-10T10:00:00Z",
        "caffeine_mg": 80,
        "stars": None,
    }
    assert log(client, red_bull, 500).json()["caffeine_mg"] == 160


def test_log_without_time_or_null_time_is_now(sign_up, red_bull):
    client = sign_up("thando")
    assert log(client, red_bull).json()["consumed_at"] == "2026-03-10T10:00:00Z"
    null = client.post(
        "/api/entries", json={"drink_id": red_bull, "size_ml": 250, "consumed_at": None}
    )
    assert null.status_code == 201
    assert null.json()["consumed_at"] == "2026-03-10T10:00:00Z"


def test_log_earlier_today_including_midnight_exactly(sign_up, red_bull):
    client = sign_up("thando")
    for hour, minute in [(0, 0), (0, 1), (8, 30), (12, 0)]:
        response = log(client, red_bull, 250, at(10, hour, minute))
        assert response.status_code == 201, (hour, minute, response.text)
    midnight = log(client, red_bull, 250, at(10, 0, 0)).json()
    assert midnight["consumed_at"] == "2026-03-09T22:00:00Z"


def test_log_with_other_offset_is_stored_in_utc(sign_up, red_bull):
    client = sign_up("thando")
    response = log(client, red_bull, 250, "2026-03-10T07:00:00Z")
    assert response.status_code == 201
    assert response.json()["consumed_at"] == "2026-03-10T07:00:00Z"


def test_log_in_future_is_422(sign_up, red_bull):
    client = sign_up("thando")
    response = log(client, red_bull, 250, at(10, 12, 0, 1))
    assert response.status_code == 422
    assert code_of(response) == "time_in_future"
    assert log(client, red_bull, 250, at(10, 12, 0)).status_code == 201  # exactly now
    assert code_of(log(client, red_bull, 250, at(11, 0, 0))) == "time_in_future"


def test_log_for_yesterday_is_not_today(sign_up, red_bull):
    client = sign_up("thando")
    for consumed_at in (at(9, 23, 59, 59), at(9, 8), at(1, 8)):
        response = log(client, red_bull, 250, consumed_at)
        assert response.status_code == 422
        assert code_of(response) == "not_today"


def test_unknown_drink_is_checked_before_the_time(sign_up):
    client = sign_up("thando")
    # Unknown drink is checked first, before the time.
    response = log(client, 99999, 250, at(11, 8))
    assert response.status_code == 404
    assert code_of(response) == "drink_not_found"


@pytest.mark.parametrize("size", [0, -5, 2001, 250.5, "250", True, None])
def test_log_bad_size_is_422(sign_up, red_bull, size):
    client = sign_up("thando")
    response = client.post("/api/entries", json={"drink_id": red_bull, "size_ml": size})
    assert response.status_code == 422
    assert code_of(response) == "validation_error"


def test_log_size_limits_are_accepted(sign_up, red_bull):
    client = sign_up("thando")
    assert log(client, red_bull, 1).status_code == 201
    assert log(client, red_bull, 2000).status_code == 201


@pytest.mark.parametrize(
    "body",
    [
        {"size_ml": 250},
        {"drink_id": 1},
        {"drink_id": "1", "size_ml": 250},
        {"drink_id": 1.5, "size_ml": 250},
        {"drink_id": 1, "size_ml": 250, "consumed_at": "2026-03-10T08:00:00"},
        {"drink_id": 1, "size_ml": 250, "consumed_at": "yesterday"},
        {"drink_id": 1, "size_ml": 250, "consumed_at": 5},
    ],
)
def test_log_bad_shape_is_422(sign_up, red_bull, body):
    client = sign_up("thando")
    response = client.post("/api/entries", json=body)
    assert response.status_code == 422
    assert code_of(response) == "validation_error"


def test_log_unknown_drink_is_404(sign_up):
    client = sign_up("thando")
    response = log(client, 424242)
    assert response.status_code == 404
    assert code_of(response) == "drink_not_found"


def test_other_users_custom_drink_is_404_when_logging_and_editing(sign_up, red_bull):
    thando = sign_up("thando")
    sipho = sign_up("sipho")
    custom = sipho.post(
        "/api/drinks", json={"name": "Secret", "serving_ml": 250, "caffeine_mg": 80}
    ).json()
    response = log(thando, custom["id"])
    assert response.status_code == 404
    assert code_of(response) == "drink_not_found"

    entry = log(thando, red_bull).json()
    response = thando.put(
        f"/api/entries/{entry['id']}", json=edit_body(custom["id"], 250, entry["consumed_at"])
    )
    assert response.status_code == 404
    assert code_of(response) == "drink_not_found"
    # The owner can log it.
    assert log(sipho, custom["id"]).status_code == 201


# Listing


def test_list_empty(sign_up):
    client = sign_up("thando")
    response = client.get("/api/entries")
    assert response.status_code == 200
    assert response.json() == {
        "today": {"date": "2026-03-10", "total_mg": 0, "entries": []},
        "yesterday": {"date": "2026-03-09", "total_mg": 0, "entries": []},
    }


def test_list_has_both_days_totals_and_order(sign_up, set_now, red_bull, coke):
    client = sign_up("thando")
    set_now(when(9, 20))
    y1 = log(client, red_bull, 250, at(9, 8)).json()
    y2 = log(client, coke, 500, at(9, 18)).json()
    set_now(when(10, 12))
    t1 = log(client, red_bull, 250, at(10, 9)).json()
    t2 = log(client, red_bull, 500, at(10, 9)).json()  # same time as t1, higher id first
    t3 = log(client, coke, 300, at(10, 0, 0)).json()
    # Another user's entries never show.
    other = sign_up("sipho")
    log(other, red_bull, 250, at(10, 9))

    body = client.get("/api/entries").json()
    assert body["today"]["date"] == "2026-03-10"
    assert body["yesterday"]["date"] == "2026-03-09"
    assert [e["id"] for e in body["today"]["entries"]] == [t2["id"], t1["id"], t3["id"]]
    assert [e["id"] for e in body["yesterday"]["entries"]] == [y2["id"], y1["id"]]
    assert body["today"]["total_mg"] == pytest.approx(80 + 160 + 9.6 * 3)
    assert body["yesterday"]["total_mg"] == pytest.approx(80 + 48)
    assert body["today"]["entries"][0]["drink_name"] == "Red Bull"
    assert body["today"]["entries"][2]["drink_name"] == "Coke"


def test_list_day_boundaries(sign_up, set_now, red_bull):
    client = sign_up("thando")
    set_now(when(8, 23, 59, 59))
    log(client, red_bull, 250, at(8, 23, 59, 59))  # two days before: not shown
    set_now(when(9, 0, 0, 0))
    mid = log(client, red_bull, 250, at(9, 0, 0)).json()  # first moment of yesterday
    set_now(when(10, 12))
    body = client.get("/api/entries").json()
    assert [e["id"] for e in body["yesterday"]["entries"]] == [mid["id"]]
    assert body["today"]["entries"] == []


def test_totals_change_after_edit_and_delete(sign_up, red_bull, coke):
    client = sign_up("thando")
    entry = log(client, red_bull, 250, at(10, 9)).json()
    assert client.get("/api/entries").json()["today"]["total_mg"] == 80
    client.put(f"/api/entries/{entry['id']}", json=edit_body(red_bull, 500, at(10, 9)))
    assert client.get("/api/entries").json()["today"]["total_mg"] == 160
    client.put(f"/api/entries/{entry['id']}", json=edit_body(coke, 500, at(10, 9)))
    assert client.get("/api/entries").json()["today"]["total_mg"] == pytest.approx(48)
    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204
    assert client.get("/api/entries").json()["today"] == {
        "date": "2026-03-10",
        "total_mg": 0,
        "entries": [],
    }


# Editing


def test_edit_changes_drink_size_and_time(sign_up, red_bull, coke):
    client = sign_up("thando")
    entry = log(client, red_bull, 250, at(10, 9)).json()
    response = client.put(
        f"/api/entries/{entry['id']}", json=edit_body(coke, 440, at(10, 7, 30))
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == entry["id"]
    assert body["drink_id"] == coke
    assert body["drink_name"] == "Coke"
    assert body["size_ml"] == 440
    assert body["consumed_at"] == "2026-03-10T05:30:00Z"
    assert body["caffeine_mg"] == pytest.approx(9.6 * 440 / 100)


def test_edit_with_unchanged_time_works(sign_up, red_bull):
    client = sign_up("thando")
    entry = log(client, red_bull, 250).json()
    response = client.put(
        f"/api/entries/{entry['id']}", json=edit_body(red_bull, 355, entry["consumed_at"])
    )
    assert response.status_code == 200
    assert response.json()["caffeine_mg"] == pytest.approx(32 * 355 / 100)


def test_edit_cannot_change_day_or_go_to_future(sign_up, set_now, red_bull):
    client = sign_up("thando")
    entry = log(client, red_bull, 250, at(10, 9)).json()
    url = f"/api/entries/{entry['id']}"
    response = client.put(url, json=edit_body(red_bull, 250, at(9, 23, 59, 59)))
    assert response.status_code == 422
    assert code_of(response) == "day_changed"
    response = client.put(url, json=edit_body(red_bull, 250, at(10, 12, 0, 1)))
    assert response.status_code == 422
    assert code_of(response) == "time_in_future"
    # Tomorrow is in the future too (future is checked before day_changed).
    assert code_of(client.put(url, json=edit_body(red_bull, 250, at(11, 0)))) == "time_in_future"
    # Nothing changed.
    assert client.get("/api/entries").json()["today"]["entries"][0]["consumed_at"] == (
        "2026-03-10T07:00:00Z"
    )

    # A yesterday entry stays on yesterday, can't move to today.
    set_now(when(9, 20))
    y = log(client, red_bull, 250, at(9, 8)).json()
    set_now(when(10, 12))
    response = client.put(
        f"/api/entries/{y['id']}", json=edit_body(red_bull, 250, at(10, 8))
    )
    assert code_of(response) == "day_changed"
    ok = client.put(f"/api/entries/{y['id']}", json=edit_body(red_bull, 250, at(9, 23, 59)))
    assert ok.status_code == 200
    assert ok.json()["consumed_at"] == "2026-03-09T21:59:00Z"


def test_edit_error_order(sign_up, set_now, red_bull):
    client = sign_up("thando")
    old = log(client, red_bull, 250, at(10, 9)).json()
    # Locked comes before drink_not_found and the time checks.
    set_now(when(12, 12))
    response = client.put(
        f"/api/entries/{old['id']}", json=edit_body(424242, 250, at(20, 8))
    )
    assert response.status_code == 409
    assert code_of(response) == "entry_locked"
    # Not found comes before everything else.
    response = client.put("/api/entries/424242", json=edit_body(424242, 250, at(20, 8)))
    assert response.status_code == 404
    assert code_of(response) == "entry_not_found"
    # drink_not_found comes before the time checks.
    set_now(when(10, 12))
    response = client.put(
        f"/api/entries/{old['id']}", json=edit_body(424242, 250, at(20, 8))
    )
    assert code_of(response) == "drink_not_found"


@pytest.mark.parametrize(
    "body",
    [
        {"drink_id": 1, "size_ml": 250},
        {"drink_id": 1, "size_ml": 0, "consumed_at": "2026-03-10T08:00:00+02:00"},
        {"drink_id": 1, "size_ml": 2001, "consumed_at": "2026-03-10T08:00:00+02:00"},
        {"drink_id": 1, "size_ml": "250", "consumed_at": "2026-03-10T08:00:00+02:00"},
        {"drink_id": 1, "size_ml": 250.5, "consumed_at": "2026-03-10T08:00:00+02:00"},
        {"drink_id": 1, "size_ml": 250, "consumed_at": "2026-03-10T08:00:00"},
        {"drink_id": 1, "size_ml": 250, "consumed_at": None},
    ],
)
def test_edit_bad_shape_is_422(sign_up, red_bull, body):
    client = sign_up("thando")
    entry = log(client, red_bull).json()
    response = client.put(f"/api/entries/{entry['id']}", json=body)
    assert response.status_code == 422
    assert code_of(response) == "validation_error"


def test_bad_entry_id_is_422(sign_up):
    client = sign_up("thando")
    assert client.delete("/api/entries/abc").status_code == 422
    assert client.put("/api/entries/abc/rating", json={"stars": 3}).status_code == 422


# Locking, with the Africa/Johannesburg midnight


def test_locking_around_midnight(sign_up, set_now, red_bull):
    client = sign_up("thando")
    set_now(when(10, 23, 59, 59))
    entry = log(client, red_bull, 250, at(10, 23, 0)).json()  # a "March 10" entry
    url = f"/api/entries/{entry['id']}"
    edit = edit_body(red_bull, 300, at(10, 23, 0))

    # Just before midnight, and for all of the next day, it is today's or yesterday's.
    for moment in (when(10, 23, 59, 59), when(11, 0, 0, 0), when(11, 23, 59, 59)):
        set_now(moment)
        assert client.put(url, json=edit).status_code == 200, moment
        assert client.put(f"{url}/rating", json={"stars": 4}).status_code == 200, moment

    # From midnight on March 12 it is two days old.
    set_now(when(12, 0, 0, 0))
    for response in (
        client.put(url, json=edit),
        client.delete(url),
        client.put(f"{url}/rating", json={"stars": 2}),
    ):
        assert response.status_code == 409
        assert code_of(response) == "entry_locked"
    # It's still there, and no longer listed.
    assert db_entry_exists(client, entry["id"]) is False  # not in today/yesterday
    set_now(when(11, 12))
    assert [e["id"] for e in client.get("/api/entries").json()["yesterday"]["entries"]] == [
        entry["id"]
    ]


def db_entry_exists(client, entry_id):
    body = client.get("/api/entries").json()
    ids = [e["id"] for day in body.values() for e in day["entries"]]
    return entry_id in ids


def test_delete_locked_and_unlocked_entries(sign_up, set_now, red_bull):
    client = sign_up("thando")
    set_now(when(9, 0, 0, 0))
    first_moment = log(client, red_bull, 250, at(9, 0, 0)).json()
    set_now(when(10, 23, 59, 59))
    assert client.delete(f"/api/entries/{first_moment['id']}").status_code == 204
    again = client.delete(f"/api/entries/{first_moment['id']}")
    assert again.status_code == 404
    assert code_of(again) == "entry_not_found"


def test_delete_just_after_midnight_locks(sign_up, set_now, red_bull, db):
    client = sign_up("thando")
    set_now(when(9, 0, 0, 0))
    entry = log(client, red_bull, 250, at(9, 0, 0)).json()
    set_now(when(11, 0, 0, 0))
    response = client.delete(f"/api/entries/{entry['id']}")
    assert response.status_code == 409
    assert code_of(response) == "entry_locked"
    assert db.get(LogEntry, entry["id"]) is not None


# Ratings


def test_rate_replaces_and_survives_edit(sign_up, red_bull, coke):
    client = sign_up("thando")
    entry = log(client, red_bull, 250, at(10, 9)).json()
    url = f"/api/entries/{entry['id']}"
    first = client.put(f"{url}/rating", json={"stars": 4})
    assert first.status_code == 200
    assert first.json()["stars"] == 4
    assert first.json()["drink_name"] == "Red Bull"
    assert client.put(f"{url}/rating", json={"stars": 2}).json()["stars"] == 2
    edited = client.put(url, json=edit_body(coke, 300, at(10, 8))).json()
    assert edited["drink_id"] == coke
    assert edited["stars"] == 2
    listed = client.get("/api/entries").json()["today"]["entries"][0]
    assert listed["stars"] == 2


def test_rating_goes_with_deleted_entry(sign_up, red_bull, db):
    client = sign_up("thando")
    entry = log(client, red_bull).json()
    client.put(f"/api/entries/{entry['id']}/rating", json={"stars": 5})
    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204
    assert db.scalar(select(LogEntry).where(LogEntry.id == entry["id"])) is None


@pytest.mark.parametrize("stars", [1, 5])
def test_rating_limits_are_accepted(sign_up, red_bull, stars):
    client = sign_up("thando")
    entry = log(client, red_bull).json()
    response = client.put(f"/api/entries/{entry['id']}/rating", json={"stars": stars})
    assert response.status_code == 200
    assert response.json()["stars"] == stars


@pytest.mark.parametrize("body", [{"stars": 0}, {"stars": 6}, {"stars": 3.5}, {"stars": "3"},
                                  {"stars": True}, {"stars": None}, {}])
def test_bad_rating_is_422(sign_up, red_bull, body):
    client = sign_up("thando")
    entry = log(client, red_bull).json()
    response = client.put(f"/api/entries/{entry['id']}/rating", json=body)
    assert response.status_code == 422
    assert code_of(response) == "validation_error"
    assert client.get("/api/entries").json()["today"]["entries"][0]["stars"] is None


def test_other_users_entry_is_404_for_edit_delete_and_rate(sign_up, red_bull):
    thando = sign_up("thando")
    sipho = sign_up("sipho")
    entry = log(thando, red_bull).json()
    url = f"/api/entries/{entry['id']}"
    for response in (
        sipho.put(url, json=edit_body(red_bull, 250, entry["consumed_at"])),
        sipho.delete(url),
        sipho.put(f"{url}/rating", json={"stars": 3}),
    ):
        assert response.status_code == 404
        assert code_of(response) == "entry_not_found"
    # Untouched.
    listed = thando.get("/api/entries").json()["today"]["entries"]
    assert [e["id"] for e in listed] == [entry["id"]]
    assert listed[0]["stars"] is None


def test_unknown_entry_is_404(sign_up):
    client = sign_up("thando")
    for response in (
        client.put("/api/entries/999", json=edit_body(1, 250, at(10, 8))),
        client.delete("/api/entries/999"),
        client.put("/api/entries/999/rating", json={"stars": 3}),
    ):
        assert response.status_code == 404
        assert code_of(response) == "entry_not_found"


def test_edit_recomputes_from_current_drink_value(sign_up, db, red_bull):
    client = sign_up("thando")
    entry = log(client, red_bull, 250).json()
    drink = db.get(Drink, red_bull)
    drink.caffeine_mg_per_100ml = 40
    db.commit()
    # Old entries keep their saved value until edited.
    assert client.get("/api/entries").json()["today"]["entries"][0]["caffeine_mg"] == 80
    response = client.put(
        f"/api/entries/{entry['id']}", json=edit_body(red_bull, 250, entry["consumed_at"])
    )
    assert response.json()["caffeine_mg"] == 100
