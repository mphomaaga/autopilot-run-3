from datetime import datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app import config
from app.api.deps import COOKIE_NAME, get_current_user
from app.clock import get_now
from app.db import get_db
from app.models import User
from app.services import accounts

router = APIRouter(tags=["account"])

CLOCK_TIME = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
COOKIE_MAX_AGE = 30 * 24 * 60 * 60


class SignUpRequest(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,30}$")
    password: str = Field(min_length=8, max_length=128)


class LogInRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=128)


class BedtimeRequest(BaseModel):
    bedtime: str = Field(pattern=CLOCK_TIME)


class UserOut(BaseModel):
    username: str
    bedtime: str


def _user_out(user: User) -> UserOut:
    return UserOut(username=user.username, bedtime=user.bedtime)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=COOKIE_MAX_AGE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
    )


@router.post("/auth/signup", status_code=201, response_model=UserOut)
def sign_up(
    body: SignUpRequest,
    response: Response,
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> UserOut:
    user, token = accounts.sign_up(db, body.username, body.password, now)
    _set_cookie(response, token)
    return _user_out(user)


@router.post("/auth/login", response_model=UserOut)
def log_in(
    body: LogInRequest,
    response: Response,
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> UserOut:
    user, token = accounts.log_in(db, body.username, body.password, now)
    _set_cookie(response, token)
    return _user_out(user)


@router.post("/auth/logout", status_code=204)
def log_out(request: Request, db: DbSession = Depends(get_db)) -> Response:
    accounts.log_out(db, request.cookies.get(COOKIE_NAME))
    response = Response(status_code=204)
    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
    )
    return response


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)) -> UserOut:
    return _user_out(user)


@router.put("/me/bedtime", response_model=UserOut)
def set_bedtime(
    body: BedtimeRequest,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
) -> UserOut:
    return _user_out(accounts.set_bedtime(db, user, body.bedtime))
