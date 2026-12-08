"""Friend requests and sharing of the top 5. Entries are created straight in the database."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Drink, Friendship, LogEntry, User
from app.services import friends as friends_service


def code(response):
    body = response.json()
    assert set(body) == {"error"}
    return body["error"]["code"]


def uid(db, username):
    return db.scalar(select(User.id).where(User.username_key == username.lower()))


@pytest.fixture()
def rate(db, clock):
    """rate(username, drink_name, stars_list): create rated entries in the database."""

    def add(username, drink_name, stars_list):
        drink = db.scalar(select(Drink).where(Drink.name == drink_name))
        if drink is None:
            drink = Drink(
                owner_id=None, name=drink_name, caffeine_mg_per_100ml=20.0, preset_sizes_ml=[250]
            )
            db.add(drink)
            db.commit()
        for i, stars in enumerate(stars_list):
            db.add(
                LogEntry(
                    user_id=uid(db, username),
                    drink_id=drink.id,
                    size_ml=250,
                    consumed_at=clock["now"] - timedelta(days=1, minutes=i),
                    caffeine_mg=50.0,
                    stars=stars,
                )
            )
        db.commit()

    return add


@pytest.fixture()
def pair(sign_up):
    """Two signed-in users: (thando, sipho)."""
    return sign_up("Thando"), sign_up("Sipho")


def befriend(sender, receiver, receiver_name):
    sent = sender.post("/api/friends", json={"username": receiver_name})
    assert sent.status_code == 201, sent.text
    accepted = receiver.post(f"/api/friends/{sent.json()['id']}/accept")
    assert accepted.status_code == 200, accepted.text
    return sent.json()["id"]


# Sending


def test_needs_login(make_client):
    client = make_client()
    assert client.get("/api/friends").status_code == 401
    assert client.post("/api/friends", json={"username": "x"}).status_code == 401
    assert client.post("/api/friends/1/accept").status_code == 401
    assert client.delete("/api/friends/1").status_code == 401


def test_send_by_username_ignoring_case(pair):
    thando, sipho = pair
    response = thando.post("/api/friends", json={"username": "SIPHO"})
    assert response.status_code == 201
    assert set(response.json()) == {"id", "username"}
    assert response.json()["username"] == "Sipho"  # as typed when the account was made


def test_send_to_unknown_user(pair):
    thando, _ = pair
    response = thando.post("/api/friends", json={"username": "nobody"})
    assert response.status_code == 404
    assert code(response) == "user_not_found"


def test_send_to_self_ignoring_case(pair):
    thando, _ = pair
    response = thando.post("/api/friends", json={"username": "tHANDO"})
    assert response.status_code == 409
    assert code(response) == "cannot_friend_self"


def test_unknown_user_is_checked_before_self_and_exists(pair):
    thando, _ = pair
    assert code(thando.post("/api/friends", json={"username": "nobody"})) == "user_not_found"


def test_send_validation(pair):
    thando, _ = pair
    assert thando.post("/api/friends", json={}).status_code == 422
    assert thando.post("/api/friends", json={"username": ""}).status_code == 422


def test_open_request_in_either_direction_blocks_a_new_one(pair):
    thando, sipho = pair
    assert thando.post("/api/friends", json={"username": "Sipho"}).status_code == 201
    again = thando.post("/api/friends", json={"username": "Sipho"})
    assert (again.status_code, code(again)) == (409, "friendship_exists")
    reverse = sipho.post("/api/friends", json={"username": "Thando"})
    assert (reverse.status_code, code(reverse)) == (409, "friendship_exists")


def test_existing_friend_blocks_a_new_request(pair):
    thando, sipho = pair
    befriend(thando, sipho, "Sipho")
    for client, name in ((thando, "Sipho"), (sipho, "Thando")):
        response = client.post("/api/friends", json={"username": name})
        assert (response.status_code, code(response)) == (409, "friendship_exists")


def test_losing_a_race_gives_409_not_500(pair, db, monkeypatch):
    """Both requests pass the check; the database's unique index refuses the second."""
    thando, sipho = pair
    assert thando.post("/api/friends", json={"username": "Sipho"}).status_code == 201
    monkeypatch.setattr(friends_service, "_find_between", lambda db, a, b: None)
    response = sipho.post("/api/friends", json={"username": "Thando"})
    assert (response.status_code, code(response)) == (409, "friendship_exists")
    assert len(db.scalars(select(Friendship)).all()) == 1


# Accepting


def test_only_the_receiver_can_accept(sign_up):
    thando = sign_up("Thando")
    sipho = sign_up("Sipho")
    other = sign_up("Zodwa")
    request_id = thando.post("/api/friends", json={"username": "Sipho"}).json()["id"]

    sender = thando.post(f"/api/friends/{request_id}/accept")
    assert (sender.status_code, code(sender)) == (403, "not_receiver")

    stranger = other.post(f"/api/friends/{request_id}/accept")
    assert (stranger.status_code, code(stranger)) == (404, "friendship_not_found")

    missing = sipho.post("/api/friends/9999/accept")
    assert (missing.status_code, code(missing)) == (404, "friendship_not_found")

    assert sipho.post(f"/api/friends/{request_id}/accept").status_code == 200


def test_accept_returns_the_requester_as_a_friend_and_is_repeatable(pair, rate):
    thando, sipho = pair
    rate("Thando", "Cappuccino", [4, 4, 4])
    request_id = thando.post("/api/friends", json={"username": "Sipho"}).json()["id"]
    first = sipho.post(f"/api/friends/{request_id}/accept")
    assert first.status_code == 200
    assert first.json() == {
        "id": request_id,
        "username": "Thando",
        "top": [{"drink_name": "Cappuccino", "average_stars": 4.0}],
    }
    again = sipho.post(f"/api/friends/{request_id}/accept")
    assert again.status_code == 200
    assert again.json() == first.json()


def test_accept_validates_the_id(pair):
    thando, _ = pair
    assert thando.post("/api/friends/abc/accept").status_code == 422


# Listing and sharing


def test_list_is_empty_at_first(pair):
    thando, _ = pair
    assert thando.get("/api/friends").json() == {"friends": [], "incoming": [], "outgoing": []}


def test_open_requests_are_incoming_and_outgoing(sign_up):
    thando = sign_up("Thando")
    sipho = sign_up("Sipho")
    sign_up("zodwa")
    sign_up("Ayanda")
    out1 = thando.post("/api/friends", json={"username": "zodwa"}).json()
    out2 = thando.post("/api/friends", json={"username": "Ayanda"}).json()
    in1 = sipho.post("/api/friends", json={"username": "Thando"}).json()

    page = thando.get("/api/friends").json()
    assert page["friends"] == []
    assert page["incoming"] == [{"id": in1["id"], "username": "Sipho"}]
    assert page["outgoing"] == [  # A to Z, ignoring case
        {"id": out2["id"], "username": "Ayanda"},
        {"id": out1["id"], "username": "zodwa"},
    ]
    assert sipho.get("/api/friends").json()["outgoing"] == [
        {"id": in1["id"], "username": "Thando"}
    ]


def test_nobody_sees_a_top_five_before_the_request_is_accepted(pair, rate):
    thando, sipho = pair
    rate("Thando", "Cappuccino", [5, 5, 5])
    rate("Sipho", "Red Bull", [4, 4, 4])
    thando.post("/api/friends", json={"username": "Sipho"})
    for client in (thando, sipho):
        page = client.get("/api/friends").json()
        assert page["friends"] == []
        assert "Cappuccino" not in str(page) and "Red Bull" not in str(page)


def test_after_accepting_both_see_each_others_top_five(pair, rate):
    thando, sipho = pair
    rate("Thando", "Cappuccino", [5, 5, 4])
    rate("Sipho", "Red Bull", [3, 3, 3])
    befriend(thando, sipho, "Sipho")
    seen_by_thando = thando.get("/api/friends").json()["friends"]
    seen_by_sipho = sipho.get("/api/friends").json()["friends"]
    assert [f["username"] for f in seen_by_thando] == ["Sipho"]
    assert seen_by_thando[0]["top"] == [{"drink_name": "Red Bull", "average_stars": 3.0}]
    assert [f["username"] for f in seen_by_sipho] == ["Thando"]
    assert seen_by_sipho[0]["top"] == [{"drink_name": "Cappuccino", "average_stars": 14 / 3}]
    assert thando.get("/api/friends").json()["incoming"] == []
    assert thando.get("/api/friends").json()["outgoing"] == []


def test_a_friend_sees_only_names_and_average_stars(pair, rate):
    thando, sipho = pair
    rate("Thando", "Cappuccino", [5, 5, 5, None, None])
    rate("Thando", "Latte", [1, 1])  # not ranked, so absent
    rate("Thando", "Espresso", [None] * 9)  # the most-logged drink: must not leak
    befriend(sipho, thando, "Thando")
    friend = sipho.get("/api/friends").json()["friends"][0]
    assert set(friend) == {"id", "username", "top"}
    assert friend["top"] == [{"drink_name": "Cappuccino", "average_stars": 5.0}]
    assert set(friend["top"][0]) == {"drink_name", "average_stars"}
    assert "Espresso" not in str(friend) and "Latte" not in str(friend)


def test_friends_top_five_covers_the_last_ninety_days_and_five_drinks(pair, rate, db, clock):
    thando, sipho = pair
    for i, name in enumerate(["D1", "D2", "D3", "D4", "D5", "D6"]):
        rate("Thando", name, [5 - (i // 2)] * 3)
    old = db.scalar(select(Drink).where(Drink.name == "D1"))
    db.add(
        LogEntry(
            user_id=uid(db, "Thando"),
            drink_id=old.id,
            size_ml=250,
            consumed_at=clock["now"] - timedelta(days=100),
            caffeine_mg=50.0,
            stars=1,
        )
    )
    db.commit()
    befriend(sipho, thando, "Thando")
    top = sipho.get("/api/friends").json()["friends"][0]["top"]
    assert [t["drink_name"] for t in top] == ["D1", "D2", "D3", "D4", "D5"]
    assert top[0]["average_stars"] == 5.0  # the old 1-star entry is ignored


def test_friends_are_listed_a_to_z_ignoring_case(sign_up):
    thando = sign_up("Thando")
    names = ["zodwa", "Ayanda", "bongani"]
    others = [sign_up(n) for n in names]
    for n in names:
        thando.post("/api/friends", json={"username": n})
    for other in others:
        other.post(
            f"/api/friends/{other.get('/api/friends').json()['incoming'][0]['id']}/accept"
        )
    listed = [f["username"] for f in thando.get("/api/friends").json()["friends"]]
    assert listed == ["Ayanda", "bongani", "zodwa"]


# Ending a friendship


def test_receiver_can_decline(pair):
    thando, sipho = pair
    request_id = thando.post("/api/friends", json={"username": "Sipho"}).json()["id"]
    assert sipho.delete(f"/api/friends/{request_id}").status_code == 204
    for client in (thando, sipho):
        assert client.get("/api/friends").json() == {
            "friends": [],
            "incoming": [],
            "outgoing": [],
        }


def test_sender_can_cancel(pair):
    thando, sipho = pair
    request_id = thando.post("/api/friends", json={"username": "Sipho"}).json()["id"]
    assert thando.delete(f"/api/friends/{request_id}").status_code == 204
    assert sipho.get("/api/friends").json()["incoming"] == []
    assert sipho.post(f"/api/friends/{request_id}/accept").status_code == 404


@pytest.mark.parametrize("remover", ["requester", "receiver"])
def test_either_person_can_remove_a_friend(pair, rate, db, remover):
    thando, sipho = pair
    rate("Thando", "Cappuccino", [5, 5, 5])
    rate("Sipho", "Latte", [5, 5, 5])
    friendship_id = befriend(thando, sipho, "Sipho")
    actor = thando if remover == "requester" else sipho
    assert actor.delete(f"/api/friends/{friendship_id}").status_code == 204
    assert db.scalars(select(Friendship)).all() == []
    for client in (thando, sipho):
        assert client.get("/api/friends").json()["friends"] == []


@pytest.mark.parametrize("first", ["requester", "receiver"])
def test_after_ending_either_person_can_send_a_new_request(pair, first):
    thando, sipho = pair
    friendship_id = befriend(thando, sipho, "Sipho")
    assert thando.delete(f"/api/friends/{friendship_id}").status_code == 204
    sender, receiver, name = (thando, sipho, "Sipho") if first == "requester" else (
        sipho,
        thando,
        "Thando",
    )
    sent = sender.post("/api/friends", json={"username": name})
    assert sent.status_code == 201
    assert receiver.post(f"/api/friends/{sent.json()['id']}/accept").status_code == 200


def test_a_stranger_cannot_delete(sign_up, db):
    thando = sign_up("Thando")
    sipho = sign_up("Sipho")
    stranger = sign_up("Zodwa")
    friendship_id = befriend(thando, sipho, "Sipho")
    response = stranger.delete(f"/api/friends/{friendship_id}")
    assert (response.status_code, code(response)) == (404, "friendship_not_found")
    assert len(db.scalars(select(Friendship)).all()) == 1
    pending = thando.post("/api/friends", json={"username": "Zodwa"}).json()["id"]
    assert sipho.delete(f"/api/friends/{pending}").status_code == 404


def test_delete_unknown_friendship(pair):
    thando, _ = pair
    response = thando.delete("/api/friends/9999")
    assert (response.status_code, code(response)) == (404, "friendship_not_found")
    assert thando.delete("/api/friends/abc").status_code == 422
