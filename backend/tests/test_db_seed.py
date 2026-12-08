import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import seed
from app.db import make_engine
from app.models import Base, Drink, LogEntry, User

BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture()
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


def catalogue(db):
    return {d.name: d for d in db.scalars(select(Drink).where(Drink.owner_id.is_(None)))}


def test_seed_adds_twenty_catalogue_drinks(db):
    seed.seed_catalogue(db)
    drinks = catalogue(db)
    assert len(drinks) == 20
    for name in [
        "Red Bull", "Monster Energy", "Score Energy", "Dragon Energy", "Filter coffee",
        "Espresso", "Cappuccino", "Coke", "Black tea",
    ]:
        assert name in drinks


def test_seed_values_match_data_model(db):
    seed.seed_catalogue(db)
    drinks = catalogue(db)
    assert drinks["Red Bull"].caffeine_mg_per_100ml == 32
    assert drinks["Red Bull"].preset_sizes_ml == [250, 355, 473]
    assert drinks["Espresso"].caffeine_mg_per_100ml == 212
    assert drinks["Espresso"].preset_sizes_ml == [30, 60]
    assert drinks["Coke"].caffeine_mg_per_100ml == 9.6
    assert drinks["Latte"].preset_sizes_ml == [350, 250]
    assert drinks["Pepsi"].caffeine_mg_per_100ml == 10.7
    assert drinks["Flat white"].caffeine_mg_per_100ml == 64
    assert drinks["Flat white"].preset_sizes_ml == [200]
    assert drinks["Green tea"].caffeine_mg_per_100ml == 12


def test_seed_twice_leaves_twenty(db):
    seed.seed_catalogue(db)
    seed.seed_catalogue(db)
    assert db.scalar(select(func.count()).select_from(Drink)) == 20


def test_seed_corrects_changed_values(db):
    seed.seed_catalogue(db)
    drinks = catalogue(db)
    drinks["Red Bull"].caffeine_mg_per_100ml = 99
    drinks["Red Bull"].preset_sizes_ml = [1]
    db.commit()
    seed.seed_catalogue(db)
    db.expire_all()
    red_bull = catalogue(db)["Red Bull"]
    assert red_bull.caffeine_mg_per_100ml == 32
    assert red_bull.preset_sizes_ml == [250, 355, 473]


def test_seed_restores_deleted_catalogue_drink(db):
    seed.seed_catalogue(db)
    db.delete(catalogue(db)["Black tea"])
    db.commit()
    seed.seed_catalogue(db)
    assert len(catalogue(db)) == 20


def test_seed_leaves_custom_drinks_and_entries_alone(db):
    user = User(username="alice", username_key="alice", password_hash="x")
    db.add(user)
    db.commit()
    seed.seed_catalogue(db)
    custom = Drink(
        owner_id=user.id, name="Red Bull", caffeine_mg_per_100ml=80, preset_sizes_ml=[333]
    )
    db.add(custom)
    db.commit()
    entry = LogEntry(
        user_id=user.id,
        drink_id=catalogue(db)["Coke"].id,
        size_ml=300,
        consumed_at=datetime(2026, 3, 10, 8, 0, tzinfo=UTC),
        caffeine_mg=28.8,
        stars=3,
    )
    db.add(entry)
    db.commit()

    seed.seed_catalogue(db)
    db.expire_all()

    assert db.scalar(select(func.count()).select_from(Drink)) == 21
    custom = db.get(Drink, custom.id)
    assert (custom.caffeine_mg_per_100ml, custom.preset_sizes_ml) == (80, [333])
    entry = db.get(LogEntry, entry.id)
    assert (entry.caffeine_mg, entry.stars, entry.size_ml) == (28.8, 3, 300)
    assert db.scalar(select(func.count()).select_from(User)) == 1


def test_seed_file_warns_figures_are_unverified():
    text = (BACKEND / "app" / "seed.py").read_text().lower()
    assert "not verified" in text
    assert "human" in text and "before launch" in text


def test_seed_runs_as_module_against_migrated_database(tmp_path):
    url = f"sqlite:///{tmp_path / 'cli.db'}"
    env = {"DATABASE_URL": url, "PATH": "/usr/bin:/bin"}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND, env=env, check=True, capture_output=True,
    )
    for _ in range(2):
        subprocess.run(
            [sys.executable, "-m", "app.seed"], cwd=BACKEND, env=env, check=True,
            capture_output=True,
        )
    engine = make_engine(url)
    with sessionmaker(bind=engine)() as session:
        assert session.scalar(select(func.count()).select_from(Drink)) == 20
    engine.dispose()
