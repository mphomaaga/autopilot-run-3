"""Favourites: the top 5 and the most-logged drink. Entries are created straight in the database."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Drink, LogEntry, User
from app.services.retention import retention_cutoff

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)  # a fixed "now" for the tests that call the service


@pytest.fixture()
def drinks(db):
    """Named drinks, by key."""
    made = {}
    for key, name in [
        ("a", "Americano"),
        ("b", "black tea"),
        ("c", "Cappuccino"),
        ("d", "Dragon Energy"),
        ("e", "Espresso"),
        ("f", "Flat white"),
        ("g", "Green tea"),
    ]:
        drink = Drink(owner_id=None, name=name, caffeine_mg_per_100ml=20.0, preset_sizes_ml=[250])
        db.add(drink)
        made[key] = drink
    db.commit()
    return made


@pytest.fixture()
def user_id(db):
    def find(username):
        return db.scalar(select(User.id).where(User.username_key == username.lower()))

    return find


@pytest.fixture()
def add_entries(db, clock):
    """add_entries(user_id, drink, stars_list, days_ago=1, hours_ago=0): one entry per item."""

    def add(uid, drink, stars_list, days_ago=1, hours_ago=0):
        when = clock["now"] - timedelta(days=days_ago, hours=hours_ago)
        for i, stars in enumerate(stars_list):
            db.add(
                LogEntry(
                    user_id=uid,
                    drink_id=drink.id,
                    size_ml=250,
                    consumed_at=when - timedelta(minutes=i),
                    caffeine_mg=50.0,
                    stars=stars,
                )
            )
        db.commit()

    return add


def names(body):
    return [t["drink_name"] for t in body["top"]]


# Top 5


def test_needs_login(make_client):
    response = make_client().get("/api/favourites")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_empty(sign_up):
    client = sign_up("thando")
    assert client.get("/api/favourites").json() == {"top": [], "most_logged": None}


def test_top_needs_three_ratings(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [5, 5])  # two ratings: not ranked
    add_entries(uid, drinks["c"], [3, 3, 3])  # three: ranked
    body = client.get("/api/favourites").json()
    assert body["top"] == [{"drink_name": "Cappuccino", "average_stars": 3.0}]


def test_unrated_entries_are_not_ratings(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [4, 4, None, None, None])  # only two ratings
    add_entries(uid, drinks["c"], [4, 4, 4, None])  # three ratings, the unrated one is ignored
    body = client.get("/api/favourites").json()
    assert body["top"] == [{"drink_name": "Cappuccino", "average_stars": 4.0}]


def test_average_is_unrounded_and_ranks_best_first(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [4, 4, 4])
    add_entries(uid, drinks["c"], [5, 5, 4])
    body = client.get("/api/favourites").json()
    assert body["top"] == [
        {"drink_name": "Cappuccino", "average_stars": 14 / 3},
        {"drink_name": "Americano", "average_stars": 4.0},
    ]


def test_at_most_five(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    for stars, key in zip([5, 4, 3, 2, 1, 1], "abcdef", strict=True):
        add_entries(uid, drinks[key], [stars] * 3)
    body = client.get("/api/favourites").json()
    assert len(body["top"]) == 5
    assert names(body) == ["Americano", "black tea", "Cappuccino", "Dragon Energy", "Espresso"]


def test_tie_goes_to_more_ratings(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [4, 4, 4])
    add_entries(uid, drinks["g"], [4, 4, 4, 4])  # same average, one more rating
    assert names(client.get("/api/favourites").json()) == ["Green tea", "Americano"]


def test_tie_after_ratings_goes_to_name_ignoring_case(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    # Same average and the same number of ratings. "black tea" sorts before "Cappuccino"
    # when case is ignored, and after it if case is not.
    add_entries(uid, drinks["c"], [4, 4, 4])
    add_entries(uid, drinks["b"], [4, 4, 4])
    add_entries(uid, drinks["a"], [4, 4, 4])
    assert names(client.get("/api/favourites").json()) == ["Americano", "black tea", "Cappuccino"]


def test_only_own_entries_count(sign_up, user_id, drinks, add_entries):
    mine = sign_up("thando")
    sign_up("sipho")
    add_entries(user_id("sipho"), drinks["a"], [5, 5, 5, 5])
    add_entries(user_id("thando"), drinks["c"], [2, 2, 2])
    body = mine.get("/api/favourites").json()
    assert body["top"] == [{"drink_name": "Cappuccino", "average_stars": 2.0}]
    assert body["most_logged"] == {"drink_name": "Cappuccino", "count": 3}


def test_ratings_past_ninety_days_are_ignored(sign_up, user_id, drinks, add_entries, clock):
    client = sign_up("thando")
    uid = user_id("thando")
    # Two recent ratings, plus old ones that haven't been deleted yet.
    add_entries(uid, drinks["a"], [5, 5])
    add_entries(uid, drinks["a"], [5, 5, 5], days_ago=91)
    assert client.get("/api/favourites").json()["top"] == []
    # Exactly on the cutoff still counts.
    cutoff = retention_cutoff(clock["now"])
    add_entries(uid, drinks["a"], [5], days_ago=(clock["now"] - cutoff).days)
    assert names(client.get("/api/favourites").json()) == ["Americano"]


# Most logged


def test_most_logged_counts_rated_and_unrated(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [None, None, None, 5])
    add_entries(uid, drinks["c"], [5, 5, 5])
    assert client.get("/api/favourites").json()["most_logged"] == {
        "drink_name": "Americano",
        "count": 4,
    }


def test_most_logged_tie_goes_to_the_most_recent(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [None, None], days_ago=3)
    add_entries(uid, drinks["c"], [None, None], days_ago=1)  # had more recently
    add_entries(uid, drinks["e"], [None, None], days_ago=2)
    assert client.get("/api/favourites").json()["most_logged"] == {
        "drink_name": "Cappuccino",
        "count": 2,
    }


def test_most_logged_ignores_entries_past_ninety_days(sign_up, user_id, drinks, add_entries):
    client = sign_up("thando")
    uid = user_id("thando")
    add_entries(uid, drinks["a"], [None] * 5, days_ago=95)  # not deleted yet, but too old
    assert client.get("/api/favourites").json()["most_logged"] is None
    add_entries(uid, drinks["c"], [None], days_ago=1)
    assert client.get("/api/favourites").json()["most_logged"] == {
        "drink_name": "Cappuccino",
        "count": 1,
    }


def test_most_logged_tie_on_time_goes_to_highest_drink_id(db, drinks, sign_up, user_id):
    from app.services import favourites

    sign_up("thando")
    uid = user_id("thando")
    for key in ("a", "c"):
        db.add(
            LogEntry(
                user_id=uid,
                drink_id=drinks[key].id,
                size_ml=250,
                consumed_at=NOW - timedelta(days=1),
                caffeine_mg=50.0,
                stars=None,
            )
        )
    db.commit()
    result = favourites.most_logged(db, uid, NOW)
    assert result.drink_name == "Cappuccino"  # created after Americano, so the higher id
