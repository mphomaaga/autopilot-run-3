"""Shared fixtures for the backend tests.

- `db`: a SQLAlchemy session on an empty test database with all tables.
- `make_client()`: a new signed-out `TestClient` on that database, with its own cookies.
- `sign_up(username)`: a `TestClient` signed in as a new user with that name.
- `set_now(dt)`: fixes the time `get_now` returns. Tests start at 2026-03-10 12:00
  Africa/Johannesburg.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.clock import get_now
from app.db import get_db, make_engine
from app.main import app
from app.models import Base
from app.services.days import TZ

START = datetime(2026, 3, 10, 12, 0, tzinfo=TZ).astimezone(UTC)
TEST_PASSWORD = "correct-horse-1"


@pytest.fixture()
def session_factory(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def clock():
    return {"now": START}


@pytest.fixture()
def make_client(session_factory, clock):
    """Returns a function that makes a new signed-out client on the test database."""

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_now] = lambda: clock["now"]
    clients: list[TestClient] = []

    def make() -> TestClient:
        # Unexpected errors come back as a 500 response, as they would in production.
        client = TestClient(app, raise_server_exceptions=False)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()
    app.dependency_overrides.clear()


@pytest.fixture()
def sign_up(make_client):
    """Returns a function: `sign_up("thando")` gives a client signed in as a new user."""

    def sign_up_user(username: str, password: str = TEST_PASSWORD) -> TestClient:
        client = make_client()
        response = client.post(
            "/api/auth/signup", json={"username": username, "password": password}
        )
        assert response.status_code == 201, response.text
        return client

    return sign_up_user


@pytest.fixture()
def set_now(clock, make_client):
    """Returns a function: `set_now(dt)` fixes the time the app sees."""

    def fix(dt: datetime) -> None:
        if dt.tzinfo is None:
            raise ValueError("set_now needs a datetime with a time zone")
        clock["now"] = dt.astimezone(UTC).replace(microsecond=0)

    return fix
