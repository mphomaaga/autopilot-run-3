from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import AwareDatetime, BaseModel, BeforeValidator, Field
from sqlalchemy.orm import Session as DbSession

from app.api.deps import get_current_user
from app.clock import get_now
from app.db import get_db
from app.models import User
from app.services import entries

router = APIRouter(tags=["entries"])

SizeMl = Annotated[int, Field(strict=True, ge=1, le=2000)]
DrinkId = Annotated[int, Field(strict=True)]


def _only_text(value: object) -> object:
    """A date-time must be sent as text: a number would otherwise be read as a timestamp."""
    if not isinstance(value, str):
        raise ValueError("must be a date-time string")
    return value


Moment = Annotated[AwareDatetime, BeforeValidator(_only_text)]


class NewEntry(BaseModel):
    drink_id: DrinkId
    size_ml: SizeMl
    consumed_at: Moment | None = None


class EntryUpdate(BaseModel):
    drink_id: DrinkId
    size_ml: SizeMl
    consumed_at: Moment


class RatingRequest(BaseModel):
    stars: Annotated[int, Field(strict=True, ge=1, le=5)]


class EntryOut(BaseModel):
    id: int
    drink_id: int
    drink_name: str
    size_ml: int
    consumed_at: datetime
    caffeine_mg: float
    stars: int | None


class LogDayOut(BaseModel):
    date: date
    total_mg: float
    entries: list[EntryOut]


class LogOut(BaseModel):
    today: LogDayOut
    yesterday: LogDayOut


@router.get("/entries", response_model=LogOut)
def list_entries(
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return entries.list_entries(db, user, now)


@router.post("/entries", status_code=201, response_model=EntryOut)
def create_entry(
    body: NewEntry,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return entries.create_entry(db, user, body.drink_id, body.size_ml, body.consumed_at, now)


@router.put("/entries/{entry_id}", response_model=EntryOut)
def update_entry(
    entry_id: int,
    body: EntryUpdate,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return entries.update_entry(
        db, user, entry_id, body.drink_id, body.size_ml, body.consumed_at, now
    )


@router.delete("/entries/{entry_id}", status_code=204)
def delete_entry(
    entry_id: int,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> Response:
    entries.delete_entry(db, user, entry_id, now)
    return Response(status_code=204)


@router.put("/entries/{entry_id}/rating", response_model=EntryOut)
def rate_entry(
    entry_id: int,
    body: RatingRequest,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return entries.rate_entry(db, user, entry_id, body.stars, now)
