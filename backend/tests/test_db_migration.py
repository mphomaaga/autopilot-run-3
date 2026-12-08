from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db import make_engine
from app.models import Base

BACKEND = Path(__file__).resolve().parent.parent
TABLES = {"users", "sessions", "drinks", "log_entries", "friendships"}


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def snapshot(engine):
    """Tables, columns, checks, unique constraints, foreign keys and indexes."""
    insp = inspect(engine)
    result = {}
    for table in sorted(insp.get_table_names()):
        if table == "alembic_version":
            continue
        result[table] = {
            "columns": sorted(
                (c["name"], c["nullable"], str(c["type"]).split("(")[0])
                for c in insp.get_columns(table)
            ),
            "checks": sorted((c["name"], c["sqltext"]) for c in insp.get_check_constraints(table)),
            "uniques": sorted(
                (u["name"], tuple(u["column_names"])) for u in insp.get_unique_constraints(table)
            ),
            "fks": sorted(
                (tuple(f["constrained_columns"]), f["referred_table"], f["options"].get("ondelete"))
                for f in insp.get_foreign_keys(table)
            ),
        }
    with engine.connect() as conn:
        result["_indexes"] = sorted(
            (name, sql)
            for name, sql in conn.execute(
                text("SELECT name, sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL")
            )
        )
    return result


@pytest.fixture()
def url(tmp_path):
    return f"sqlite:///{tmp_path / 'migrated.db'}"


def test_upgrade_creates_all_tables_and_downgrade_removes_them(url):
    config = alembic_config(url)
    command.upgrade(config, "head")
    engine = make_engine(url)
    assert TABLES <= set(inspect(engine).get_table_names())
    engine.dispose()

    command.downgrade(config, "base")
    engine = make_engine(url)
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    with engine.connect() as conn:
        left = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL")
        ).all()
    assert left == []
    engine.dispose()


def test_migration_matches_models(url, tmp_path):
    command.upgrade(alembic_config(url), "head")
    migrated = make_engine(url)

    from_models = make_engine(f"sqlite:///{tmp_path / 'models.db'}")
    Base.metadata.create_all(from_models)

    migrated_snapshot = snapshot(migrated)
    models_snapshot = snapshot(from_models)
    assert set(migrated_snapshot) == TABLES | {"_indexes"}
    assert migrated_snapshot == models_snapshot

    # Alembic's own comparison finds nothing left to migrate.
    with migrated.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
    migrated.dispose()
    from_models.dispose()


def test_migrated_database_has_foreign_keys_and_defaults(url):
    command.upgrade(alembic_config(url), "head")
    engine = make_engine(url)
    with engine.begin() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
        conn.execute(
            text("INSERT INTO users (username, username_key, password_hash) VALUES ('abc','abc','x')")
        )
        assert conn.execute(text("SELECT bedtime FROM users")).scalar() == "23:00"
    engine.dispose()
