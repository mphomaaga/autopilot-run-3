import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.errors import ApiError, register_handlers

SECRET = "super-secret-value-123"


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert list(body) == ["error"]
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]
    return body["error"]["message"]


@pytest.fixture()
def small_app():
    class Body(BaseModel):
        count: int
        name: str

    app = FastAPI()
    register_handlers(app)

    @app.post("/raise-api-error")
    def raise_api_error():
        raise ApiError(409, "entry_locked", "You can only change drinks from today and yesterday.")

    @app.post("/boom")
    def boom():
        raise RuntimeError(f"secret detail {SECRET}")

    @app.post("/body")
    def body(payload: Body):
        return {}

    @app.get("/item/{item_id}")
    def item(item_id: int):
        return {}

    return TestClient(app, raise_server_exceptions=False)


def test_api_error(small_app):
    response = small_app.post("/raise-api-error")
    message = assert_error(response, 409, "entry_locked")
    assert message == "You can only change drinks from today and yesterday."


def test_unexpected_failure_is_500_internal_error(small_app, caplog):
    with caplog.at_level(logging.ERROR):
        response = small_app.post("/boom")
    message = assert_error(response, 500, "internal_error")
    assert SECRET not in message
    assert SECRET not in response.text
    assert any(r.exc_info for r in caplog.records)  # logged for the developers


def test_validation_error_names_the_field(small_app):
    message = assert_error(small_app.post("/body", json={"name": "x"}), 422, "validation_error")
    assert "count" in message


def test_validation_error_never_repeats_the_value(small_app):
    response = small_app.post("/body", json={"count": SECRET, "name": SECRET})
    message = assert_error(response, 422, "validation_error")
    assert SECRET not in message
    assert SECRET not in response.text
    assert "count" in message


def test_path_parameter_validation_error(small_app):
    response = small_app.get(f"/item/{SECRET}")
    message = assert_error(response, 422, "validation_error")
    assert SECRET not in response.text
    assert "item_id" in message


def test_malformed_json_is_validation_error(small_app):
    response = small_app.post(
        "/body", content=f'{{"count": {SECRET}', headers={"Content-Type": "application/json"}
    )
    assert_error(response, 422, "validation_error")
    assert SECRET not in response.text


# The real app


def test_unknown_path_is_404_not_found(make_client):
    client = make_client()
    assert_error(client.get("/api/nope"), 404, "not_found")
    assert_error(client.get("/nope"), 404, "not_found")
    assert_error(client.post("/api/nope/deeper"), 404, "not_found")


def test_wrong_method_is_405_method_not_allowed(make_client):
    client = make_client()
    response = client.delete("/api/health")
    assert_error(response, 405, "method_not_allowed")
    assert "GET" in response.headers["allow"]
    assert_error(client.get("/api/auth/signup"), 405, "method_not_allowed")


def test_signup_validation_error_does_not_repeat_the_password(make_client):
    client = make_client()
    response = client.post("/api/auth/signup", json={"username": "ok_name", "password": SECRET[:7]})
    assert_error(response, 422, "validation_error")
    assert SECRET[:7] not in response.text
    response = client.post("/api/auth/signup", json={"username": "bad name " + SECRET, "password": "x" * 8})
    assert_error(response, 422, "validation_error")
    assert SECRET not in response.text


def test_not_authenticated_uses_the_format(make_client):
    assert_error(make_client().get("/api/me"), 401, "not_authenticated")


def test_unexpected_failure_in_the_real_app(make_client, monkeypatch):
    from app.services import accounts

    def explode(*args, **kwargs):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(accounts, "user_for_token", explode)
    client = make_client()
    client.cookies.set("session", "anything")
    assert_error(client.get("/api/me"), 500, "internal_error")
