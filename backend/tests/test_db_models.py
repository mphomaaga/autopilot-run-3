from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db import make_engine
from app.models import Base, Drink, Friendship, LogEntry, Session, User, UTCDateTime

NOW = datetime(2026, 3, 10, 10, 0, tzinfo=UTC)


@pytest.fixture()
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


def make_user(db, name="alice"):
    user = User(username=name, username_key=name.lower(), password_hash="x")
    db.add(user)
    db.commit()
    return user


def make_drink(db, owner=None, name="Test drink"):
    drink = Drink(
        owner_id=owner.id if owner else None,
        name=name,
        caffeine_mg_per_100ml=32,
        preset_sizes_ml=[250],
    )
    db.add(drink)
    db.commit()
    return drink


def make_entry(db, user, drink, **kwargs):
    values = dict(
        user_id=user.id, drink_id=drink.id, size_ml=250, consumed_at=NOW, caffeine_mg=80.0
    )
    values.update(kwargs)
    entry = LogEntry(**values)
    db.add(entry)
    db.commit()
    return entry


def test_foreign_keys_are_on(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_user_defaults(db):
    user = make_user(db)
    assert user.bedtime == "23:00"
    db.execute(
        text("INSERT INTO users (username, username_key, password_hash) VALUES ('bob', 'bob', 'x')")
    )
    assert db.execute(text("SELECT bedtime FROM users WHERE username='bob'")).scalar() == "23:00"


@pytest.mark.parametrize("name", ["ab", "a" * 31])
def test_username_length_check(db, name):
    db.add(User(username=name, username_key=name.lower()[:30], password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_username_key_is_unique(db):
    make_user(db, "Alice")
    db.add(User(username="ALICE", username_key="alice", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("stars", [0, 6])
def test_stars_out_of_range_refused(db, stars):
    user, drink = make_user(db), None
    drink = make_drink(db)
    db.add(
        LogEntry(
            user_id=user.id, drink_id=drink.id, size_ml=250, consumed_at=NOW,
            caffeine_mg=80.0, stars=stars,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("stars", [None, 1, 5])
def test_stars_valid_values_accepted(db, stars):
    entry = make_entry(db, make_user(db), make_drink(db), stars=stars)
    assert entry.stars == stars


@pytest.mark.parametrize("size", [0, 2001])
def test_size_ml_out_of_range_refused(db, size):
    user, drink = make_user(db), make_drink(db)
    db.add(
        LogEntry(
            user_id=user.id, drink_id=drink.id, size_ml=size, consumed_at=NOW, caffeine_mg=80.0
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("size", [1, 2000])
def test_size_ml_limits_accepted(db, size):
    make_entry(db, make_user(db), make_drink(db), size_ml=size)


def test_caffeine_must_be_positive(db):
    user, drink = make_user(db), make_drink(db)
    db.add(Drink(owner_id=None, name="Zero", caffeine_mg_per_100ml=0, preset_sizes_ml=[1]))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(
        LogEntry(user_id=user.id, drink_id=drink.id, size_ml=1, consumed_at=NOW, caffeine_mg=0)
    )
    with pytest.raises(IntegrityError):
        db.commit()


def test_drink_name_length(db):
    db.add(Drink(name="", caffeine_mg_per_100ml=1, preset_sizes_ml=[1]))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(Drink(name="x" * 61, caffeine_mg_per_100ml=1, preset_sizes_ml=[1]))
    with pytest.raises(IntegrityError):
        db.commit()


def test_catalogue_names_unique_but_custom_names_can_repeat(db):
    make_drink(db, name="Same")
    db.add(Drink(owner_id=None, name="Same", caffeine_mg_per_100ml=1, preset_sizes_ml=[1]))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    alice, bob = make_user(db, "alice"), make_user(db, "bob")
    make_drink(db, owner=alice, name="Same")
    make_drink(db, owner=bob, name="Same")
    make_drink(db, owner=bob, name="Same")


def test_preset_sizes_round_trip_as_list(db):
    drink = Drink(name="Latte", caffeine_mg_per_100ml=18, preset_sizes_ml=[350, 250])
    db.add(drink)
    db.commit()
    db.expire_all()
    assert db.get(Drink, drink.id).preset_sizes_ml == [350, 250]


def test_friendship_with_yourself_refused(db):
    user = make_user(db)
    db.add(Friendship(requester_id=user.id, receiver_id=user.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_friendship_status_check_and_default(db):
    a, b = make_user(db, "alice"), make_user(db, "bob")
    friendship = Friendship(requester_id=a.id, receiver_id=b.id)
    db.add(friendship)
    db.commit()
    assert friendship.status == "pending"
    friendship.status = "blocked"
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("reverse", [False, True])
def test_second_friendship_between_same_pair_refused(db, reverse):
    a, b = make_user(db, "alice"), make_user(db, "bob")
    db.add(Friendship(requester_id=a.id, receiver_id=b.id))
    db.commit()
    first, second = (b.id, a.id) if reverse else (a.id, b.id)
    db.add(Friendship(requester_id=first, receiver_id=second))
    with pytest.raises(IntegrityError):
        db.commit()


def test_friendships_with_different_people_allowed(db):
    a, b, c = make_user(db, "alice"), make_user(db, "bob"), make_user(db, "carol")
    db.add_all(
        [
            Friendship(requester_id=a.id, receiver_id=b.id),
            Friendship(requester_id=a.id, receiver_id=c.id),
            Friendship(requester_id=c.id, receiver_id=b.id),
        ]
    )
    db.commit()


def test_deleting_log_entry_deletes_its_rating(db):
    user, drink = make_user(db), make_drink(db)
    entry = make_entry(db, user, drink, stars=4)
    db.delete(entry)
    db.commit()
    assert db.scalar(select(LogEntry).where(LogEntry.id == entry.id)) is None
    assert db.execute(text("SELECT count(*) FROM log_entries WHERE stars IS NOT NULL")).scalar() == 0


def test_deleting_user_deletes_sessions_friendships_entries_and_custom_drinks(db):
    alice, bob = make_user(db, "alice"), make_user(db, "bob")
    custom = make_drink(db, owner=alice, name="Mine")
    make_entry(db, alice, custom)
    db.add_all(
        [
            Session(user_id=alice.id, token_hash="a" * 64, expires_at=NOW + timedelta(days=30)),
            Session(user_id=bob.id, token_hash="b" * 64, expires_at=NOW + timedelta(days=30)),
            Friendship(requester_id=alice.id, receiver_id=bob.id),
        ]
    )
    db.commit()

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": alice.id})
    db.commit()

    assert db.execute(text("SELECT count(*) FROM sessions")).scalar() == 1
    assert db.execute(text("SELECT user_id FROM sessions")).scalar() == bob.id
    assert db.execute(text("SELECT count(*) FROM friendships")).scalar() == 0
    assert db.execute(text("SELECT count(*) FROM log_entries")).scalar() == 0
    assert db.execute(text("SELECT count(*) FROM drinks")).scalar() == 0


def test_deleting_receiver_deletes_friendship_too(db):
    alice, bob = make_user(db, "alice"), make_user(db, "bob")
    db.add(Friendship(requester_id=alice.id, receiver_id=bob.id))
    db.commit()
    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": bob.id})
    db.commit()
    assert db.execute(text("SELECT count(*) FROM friendships")).scalar() == 0


def test_drink_with_log_entries_cannot_be_deleted(db):
    user, drink = make_user(db), make_drink(db)
    make_entry(db, user, drink)
    with pytest.raises(IntegrityError):
        db.execute(text("DELETE FROM drinks WHERE id = :id"), {"id": drink.id})


def test_utc_datetime_refuses_naive_value(db):
    user = make_user(db)
    db.add(Session(user_id=user.id, token_hash="a" * 64, expires_at=datetime(2026, 3, 10, 8, 0)))
    with pytest.raises(Exception) as excinfo:
        db.commit()
    assert "time zone" in str(excinfo.value)


def test_utc_datetime_converts_to_utc_and_sets_timezone(db):
    user = make_user(db)
    plus_two = timezone(timedelta(hours=2))
    db.add(
        Session(
            user_id=user.id,
            token_hash="a" * 64,
            expires_at=datetime(2026, 3, 10, 8, 0, tzinfo=plus_two),
        )
    )
    db.commit()
    db.expire_all()
    value = db.scalar(select(Session.expires_at))
    assert value == datetime(2026, 3, 10, 6, 0, tzinfo=UTC)
    assert value.utcoffset() == timedelta(0)
    assert value.tzinfo is not None
    assert db.execute(text("SELECT expires_at FROM sessions")).scalar().startswith("2026-03-10 06:00")


def test_utc_datetime_passes_none_through():
    t = UTCDateTime()
    assert t.process_bind_param(None, None) is None
    assert t.process_result_value(None, None) is None
