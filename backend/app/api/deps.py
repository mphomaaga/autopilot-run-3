from datetime import datetime

from fastapi import Depends, Request
from sqlalchemy.orm import Session as DbSession

from app.clock import get_now
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.services import accounts

COOKIE_NAME = "session"


def get_current_user(
    request: Request,
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> User:
    """The signed-in user, or 401 `not_authenticated`."""
    user = accounts.user_for_token(db, request.cookies.get(COOKIE_NAME), now)
    if user is None:
        raise ApiError(401, "not_authenticated", "Please sign in.")
    return user
