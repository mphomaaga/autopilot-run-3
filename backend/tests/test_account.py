from datetime import timedelta

import pytest
from sqlalchemy import select

from app import config
from app.models import Session, User
from app.services.accounts import hash_token

PASSWORD = "correct-horse-1"


def signup(client, username="Thando", password=PASSWORD):
    return client.post("/api/auth/signup", json={"username": username, "password": password})


def login(client, username="Thando", password=PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def error_of(response):
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    return body["error"]["code"]


# Sign-up


def test_signup_signs_in_and_defaults_bedtime(make_client):
    client = make_client()
    response = signup(client)
    assert response.status_code == 201
    assert response.json() == {"username": "Thando", "bedtime": "23:00"}
    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json() == {"username": "Thando", "bedtime": "23:00"}


@pytest.mark.parametrize(
    ("username", "ok"),
    [
        ("ab", False),
        ("abc", True),
        ("a" * 30, True),
        ("a" * 31, False),
        ("has space", False),
        ("has-hyphen", False),
        ("café_x", False),
        ("under_score_9", True),
        ("abc\n", False),
        ("", False),
    ],
)
def test_username_rules(make_client, username, ok):
    response = signup(make_client(), username=username)
    if ok:
        assert response.status_code == 201
        assert response.json()["username"] == username
    else:
        assert response.status_code == 422
        assert error_of(response) == "validation_error"


@pytest.mark.parametrize(
    ("length", "ok"), [(7, False), (8, True), (128, True), (129, False)]
)
def test_password_length(make_client, length, ok):
    response = signup(make_client(), password="p" * length)
    assert response.status_code == (201 if ok else 422)
    if not ok:
        assert error_of(response) == "validation_error"


def test_password_is_used_as_typed_including_spaces(make_client):
    password = "  spaced out  "
    signup(make_client(), password=password)
    assert login(make_client(), password=password).status_code == 200
    assert login(make_client(), password=password.strip()).status_code == 401


def test_missing_fields_and_wrong_types_are_422(make_client):
    client = make_client()
    assert client.post("/api/auth/signup", json={}).status_code == 422
    assert client.post("/api/auth/signup", json={"username": 12345}).status_code == 422
    assert client.post("/api/auth/signup", json=["x"]).status_code == 422
    assert client.post("/api/auth/signup", content="not json").status_code == 422


def test_usernames_are_not_case_sensitive(make_client):
    signup(make_client(), username="Thando")
    taken = signup(make_client(), username="thando")
    assert taken.status_code == 409
    assert error_of(taken) == "username_taken"
    assert signup(make_client(), username="THANDO").status_code == 409
    other = make_client()
    response = login(other, username="THANDO")
    assert response.status_code == 200
    assert response.json()["username"] == "Thando"


def test_only_an_argon2id_hash_is_stored(make_client, db):
    client = make_client()
    signup(client)
    user = db.scalars(select(User)).one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert user.username == "Thando"
    assert user.username_key == "thando"


# Login


def test_login_wrong_password_and_unknown_user_look_the_same(make_client):
    signup(make_client())
    client = make_client()
    wrong = login(client, password="not-the-password")
    unknown = login(client, username="nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert error_of(wrong) == "invalid_credentials"


def test_login_is_looser_than_signup(make_client):
    client = make_client()
    response = login(client, username="bad name!", password="x")
    assert response.status_code == 401
    assert login(client, username="", password="x").status_code == 422
    assert login(client, username="a" * 129, password="x").status_code == 422
    assert login(client, username="a", password="x" * 129).status_code == 422


def test_login_signs_in(make_client):
    signup(make_client())
    client = make_client()
    assert client.get("/api/me").status_code == 401
    assert login(client).status_code == 200
    assert client.get("/api/me").json()["username"] == "Thando"


# Session lifetime


def test_session_lasts_30_days_from_sign_in_and_is_not_extended(make_client, set_now, clock):
    client = make_client()
    signup(client)
    start = clock["now"]
    set_now(start + timedelta(days=29, hours=23))
    assert client.get("/api/me").status_code == 200  # using the app...
    set_now(start + timedelta(days=30) - timedelta(seconds=1))
    assert client.get("/api/me").status_code == 200  # ...does not extend it
    set_now(start + timedelta(days=30))
    response = client.get("/api/me")
    assert response.status_code == 401
    assert error_of(response) == "not_authenticated"


def test_login_starts_a_fresh_30_days(make_client, set_now, clock):
    signup(make_client())
    start = clock["now"]
    set_now(start + timedelta(days=20))
    client = make_client()
    login(client)
    set_now(start + timedelta(days=49))
    assert client.get("/api/me").status_code == 200
    set_now(start + timedelta(days=50))
    assert client.get("/api/me").status_code == 401


def test_logout_deletes_the_session(make_client, db):
    client = make_client()
    signup(client)
    old_cookie = client.cookies["session"]
    assert len(db.scalars(select(Session)).all()) == 1
    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert db.scalars(select(Session)).all() == []
    # The old cookie no longer works.
    other = make_client()
    other.cookies.set("session", old_cookie)
    me = other.get("/api/me")
    assert me.status_code == 401
    assert error_of(me) == "not_authenticated"
    assert "max-age=0" in response.headers["set-cookie"].lower()


def test_logout_without_a_session_is_204(make_client):
    client = make_client()
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set("session", "garbage")
    assert client.post("/api/auth/logout").status_code == 204


def test_logout_only_ends_that_session(make_client):
    signup(make_client())
    first = make_client()
    second = make_client()
    login(first)
    login(second)
    first.post("/api/auth/logout")
    assert first.get("/api/me").status_code == 401
    assert second.get("/api/me").status_code == 200


# Cookie


def cookie_attributes(response):
    header = response.headers["set-cookie"]
    parts = [p.strip() for p in header.split(";")]
    name, _, value = parts[0].partition("=")
    attributes = {}
    for part in parts[1:]:
        key, _, val = part.partition("=")
        attributes[key.lower()] = val
    return name, value, attributes


def test_cookie_attributes(make_client):
    response = signup(make_client())
    name, value, attributes = cookie_attributes(response)
    assert name == "session"
    assert len(value) >= 40
    assert "httponly" in attributes
    assert attributes["samesite"].lower() == "lax"
    assert attributes["path"] == "/"
    assert attributes["max-age"] == "2592000"
    assert "secure" not in attributes


def test_cookie_is_secure_only_when_configured(make_client, monkeypatch):
    monkeypatch.setattr(config, "COOKIE_SECURE", True)
    client = make_client()
    response = signup(client)
    assert "secure" in cookie_attributes(response)[2]
    signup_again = login(make_client())
    assert signup_again.status_code == 200
    assert "secure" in cookie_attributes(signup_again)[2]


def test_login_sets_the_same_cookie(make_client):
    signup(make_client())
    _, _, attributes = cookie_attributes(login(make_client()))
    assert attributes["max-age"] == "2592000"
    assert "httponly" in attributes


def test_database_holds_only_the_token_hash(make_client, db):
    client = make_client()
    token = cookie_attributes(signup(client))[1]
    row = db.scalars(select(Session)).one()
    assert row.token_hash == hash_token(token)
    assert row.token_hash != token
    assert token not in row.token_hash


# Bedtime


@pytest.mark.parametrize("bedtime", ["00:00", "09:00", "11:59", "23:59", "00:01"])
def test_bedtime_accepts_any_time(sign_up, bedtime):
    client = sign_up("thando")
    response = client.put("/api/me/bedtime", json={"bedtime": bedtime})
    assert response.status_code == 200
    assert response.json() == {"username": "thando", "bedtime": bedtime}
    assert client.get("/api/me").json()["bedtime"] == bedtime


@pytest.mark.parametrize(
    "bedtime", ["24:00", "9:00", "09:60", "23:5", "23:00:00", "", "09:00\n", " 09:00", 900, None]
)
def test_bedtime_rejects_bad_values(sign_up, bedtime):
    client = sign_up("thando")
    response = client.put("/api/me/bedtime", json={"bedtime": bedtime})
    assert response.status_code == 422
    assert error_of(response) == "validation_error"
    assert client.get("/api/me").json()["bedtime"] == "23:00"


def test_bedtime_needs_a_body(sign_up):
    client = sign_up("thando")
    assert client.put("/api/me/bedtime", json={}).status_code == 422


def test_bedtime_changes_only_the_signed_in_user(sign_up, db):
    thando = sign_up("thando")
    sign_up("sipho")
    thando.put("/api/me/bedtime", json={"bedtime": "21:30"})
    users = {u.username: u.bedtime for u in db.scalars(select(User))}
    assert users == {"thando": "21:30", "sipho": "23:00"}


def test_signed_out_gets_401_before_422(make_client):
    client = make_client()
    valid = client.put("/api/me/bedtime", json={"bedtime": "21:00"})
    assert valid.status_code == 401
    assert error_of(valid) == "not_authenticated"
    invalid = client.put("/api/me/bedtime", json={"bedtime": "24:00"})
    assert invalid.status_code == 401
    assert client.get("/api/me").status_code == 401


def test_signed_out_gets_401_before_malformed_json_422(make_client, sign_up):
    client = make_client()
    headers = {"content-type": "application/json"}
    response = client.put("/api/me/bedtime", content="{not json", headers=headers)
    assert response.status_code == 401
    assert error_of(response) == "not_authenticated"
    assert client.put("/api/me/bedtime", content="", headers=headers).status_code == 401
    # Signed in, the same requests are 422 validation_error.
    signed_in = sign_up("thando")
    response = signed_in.put("/api/me/bedtime", content="{not json", headers=headers)
    assert response.status_code == 422
    assert error_of(response) == "validation_error"
    assert signed_in.put("/api/me/bedtime", content="[1]", headers=headers).status_code == 422
    # Endpoints that need no login still give 422.
    public = make_client().post("/api/auth/login", content="{not json", headers=headers)
    assert public.status_code == 422


def test_fixtures_start_at_noon_in_johannesburg(make_client, set_now, clock):
    from datetime import UTC, datetime

    assert clock["now"] == datetime(2026, 3, 10, 10, 0, tzinfo=UTC)
    set_now(datetime(2026, 3, 11, 0, 0, tzinfo=UTC))
    assert clock["now"] == datetime(2026, 3, 11, 0, 0, tzinfo=UTC)
