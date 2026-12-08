import pytest
from sqlalchemy import select

from app.models import Drink
from app.seed import CATALOGUE, seed_catalogue


@pytest.fixture()
def catalogue(db):
    seed_catalogue(db)
    db.commit()


def error_of(response):
    body = response.json()
    assert set(body) == {"error"}
    return body["error"]["code"]


def new_drink(name="Res coffee", serving_ml=330, caffeine_mg=100):
    return {"name": name, "serving_ml": serving_ml, "caffeine_mg": caffeine_mg}


def test_requires_login(make_client, catalogue):
    client = make_client()
    assert client.get("/api/drinks").status_code == 401
    assert client.post("/api/drinks", json=new_drink()).status_code == 401


def test_catalogue_sorted_by_name_ignoring_case_then_id(sign_up, catalogue):
    client = sign_up("thando")
    drinks = client.get("/api/drinks").json()
    assert len(drinks) == len(CATALOGUE) == 20
    names = [d["name"] for d in drinks]
    assert names == sorted(names, key=str.casefold)
    red_bull = next(d for d in drinks if d["name"] == "Red Bull")
    assert red_bull == {
        "id": red_bull["id"],
        "name": "Red Bull",
        "is_custom": False,
        "caffeine_mg_per_100ml": 32,
        "preset_sizes_ml": [250, 355, 473],
    }


def test_custom_drinks_sorted_with_catalogue_and_ties_by_id(sign_up, catalogue):
    client = sign_up("thando")
    first = client.post("/api/drinks", json=new_drink("aaa")).json()
    second = client.post("/api/drinks", json=new_drink("AAA")).json()
    client.post("/api/drinks", json=new_drink("zzz"))
    drinks = client.get("/api/drinks").json()
    names = [d["name"] for d in drinks]
    assert names[:2] == ["aaa", "AAA"]
    assert names[-1] == "zzz"
    assert first["id"] < second["id"]
    assert [d["id"] for d in drinks[:2]] == [first["id"], second["id"]]


def test_user_sees_only_own_custom_drinks(sign_up, catalogue):
    thando = sign_up("thando")
    sipho = sign_up("sipho")
    thando.post("/api/drinks", json=new_drink("Thando special"))
    sipho.post("/api/drinks", json=new_drink("Sipho special"))
    thando_names = [d["name"] for d in thando.get("/api/drinks").json()]
    sipho_names = [d["name"] for d in sipho.get("/api/drinks").json()]
    assert "Thando special" in thando_names and "Sipho special" not in thando_names
    assert "Sipho special" in sipho_names and "Thando special" not in sipho_names
    assert len(thando_names) == len(sipho_names) == 21


def test_create_custom_drink_stores_mg_per_100ml_unrounded(sign_up, db, catalogue):
    client = sign_up("thando")
    response = client.post("/api/drinks", json=new_drink("Mine", 250, 80))
    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Mine",
        "is_custom": True,
        "caffeine_mg_per_100ml": 32,
        "preset_sizes_ml": [250],
    }
    odd = client.post("/api/drinks", json=new_drink("Odd", 333, 80)).json()
    assert odd["caffeine_mg_per_100ml"] == 80 * 100 / 333
    stored = db.scalar(select(Drink).where(Drink.id == odd["id"]))
    assert stored.caffeine_mg_per_100ml == 80 * 100 / 333


def test_logging_custom_drink_works_out_caffeine_from_size(sign_up, catalogue):
    client = sign_up("thando")
    drink = client.post("/api/drinks", json=new_drink("Mine", 250, 80)).json()
    entry = client.post("/api/entries", json={"drink_id": drink["id"], "size_ml": 500})
    assert entry.status_code == 201
    assert entry.json()["caffeine_mg"] == 160


def test_name_is_trimmed_and_may_repeat(sign_up, catalogue):
    client = sign_up("thando")
    one = client.post("/api/drinks", json=new_drink("  Mine  "))
    two = client.post("/api/drinks", json=new_drink("Mine"))
    assert one.status_code == two.status_code == 201
    assert one.json()["name"] == "Mine"
    assert one.json()["id"] != two.json()["id"]


@pytest.mark.parametrize(
    "body",
    [
        new_drink(name=""),
        new_drink(name="   "),
        new_drink(name="x" * 61),
        new_drink(name=" " + "x" * 61 + " "),
        new_drink(serving_ml=0),
        new_drink(serving_ml=2001),
        new_drink(serving_ml=250.5),
        new_drink(serving_ml="250"),
        new_drink(serving_ml=True),
        new_drink(caffeine_mg=0),
        new_drink(caffeine_mg=1001),
        new_drink(caffeine_mg=80.5),
        new_drink(caffeine_mg="80"),
        {"serving_ml": 250, "caffeine_mg": 80},
        {"name": "x", "caffeine_mg": 80},
        {"name": "x", "serving_ml": 250},
        {"name": 5, "serving_ml": 250, "caffeine_mg": 80},
    ],
)
def test_invalid_custom_drink_is_422(sign_up, catalogue, body):
    client = sign_up("thando")
    response = client.post("/api/drinks", json=body)
    assert response.status_code == 422
    assert error_of(response) == "validation_error"
    assert len(client.get("/api/drinks").json()) == 20


@pytest.mark.parametrize(
    "body",
    [
        new_drink(name="x"),
        new_drink(name="x" * 60),
        new_drink(name=" " + "x" * 60 + " "),
        new_drink(serving_ml=1),
        new_drink(serving_ml=2000),
        new_drink(caffeine_mg=1),
        new_drink(caffeine_mg=1000),
    ],
)
def test_limits_are_accepted(sign_up, catalogue, body):
    client = sign_up("thando")
    response = client.post("/api/drinks", json=body)
    assert response.status_code == 201, response.text
    assert response.json()["preset_sizes_ml"] == [body["serving_ml"]]


def test_body_must_be_json_object(sign_up):
    client = sign_up("thando")
    assert client.post("/api/drinks", json=[1, 2]).status_code == 422
    assert client.post("/api/drinks", content=b"nope").status_code == 422
