import hashlib
import secrets
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.errors import ApiError
from app.models import Session, User

SESSION_LIFETIME = timedelta(days=30)
DEFAULT_BEDTIME = "23:00"

_hasher = PasswordHasher()  # argon2id, default settings
# Checked when the username is unknown, so a miss takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "The username or password is wrong.")


def _start_session(db: DbSession, user: User, now: datetime) -> str:
    """Create a session that lasts 30 days from now. Returns the cookie token."""
    token = secrets.token_urlsafe(32)
    db.add(
        Session(user_id=user.id, token_hash=hash_token(token), expires_at=now + SESSION_LIFETIME)
    )
    db.commit()
    return token


def sign_up(db: DbSession, username: str, password: str, now: datetime) -> tuple[User, str]:
    key = username.lower()
    taken = ApiError(409, "username_taken", "That username is already taken.")
    if db.scalar(select(User.id).where(User.username_key == key)) is not None:
        raise taken
    user = User(
        username=username,
        username_key=key,
        password_hash=_hasher.hash(password),
        bedtime=DEFAULT_BEDTIME,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise taken from None
    return user, _start_session(db, user, now)


def log_in(db: DbSession, username: str, password: str, now: datetime) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.username_key == username.lower()))
    stored = user.password_hash if user else _DUMMY_HASH
    try:
        _hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        raise _invalid_credentials() from None
    if user is None:
        raise _invalid_credentials()
    return user, _start_session(db, user, now)


def user_for_token(db: DbSession, token: str | None, now: datetime) -> User | None:
    """The user a cookie token belongs to, or None if it's unknown or expired."""
    if not token:
        return None
    return db.scalar(
        select(User)
        .join(Session, Session.user_id == User.id)
        .where(Session.token_hash == hash_token(token), Session.expires_at > now)
    )


def log_out(db: DbSession, token: str | None) -> None:
    if not token:
        return
    session = db.scalar(select(Session).where(Session.token_hash == hash_token(token)))
    if session is not None:
        db.delete(session)
        db.commit()


def set_bedtime(db: DbSession, user: User, bedtime: str) -> User:
    user.bedtime = bedtime
    db.commit()
    return user
