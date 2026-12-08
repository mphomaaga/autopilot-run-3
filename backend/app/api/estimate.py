from datetime import date, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.api.deps import get_current_user
from app.clock import get_now
from app.db import get_db
from app.models import User
from app.services import estimate as estimate_service

router = APIRouter(tags=["estimate"])


class SafeToSleep(BaseModel):
    is_safe_now: bool
    at: datetime | None


class Today(BaseModel):
    date: date
    total_mg: float
    limit_mg: int
    limit_reached: bool


class Bedtime(BaseModel):
    time: str
    at: datetime
    estimated_mg: float


class CurvePoint(BaseModel):
    at: datetime
    mg: float


class Curve(BaseModel):
    start: datetime
    end: datetime
    points: list[CurvePoint]


class Estimate(BaseModel):
    as_of: datetime
    current_mg: float
    safe_to_sleep: SafeToSleep
    today: Today
    bedtime: Bedtime
    curve: Curve


class WeekDay(BaseModel):
    date: date
    total_mg: float


class Week(BaseModel):
    days: list[WeekDay]


@router.get("/estimate", response_model=Estimate, operation_id="getEstimate")
def get_estimate(
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return estimate_service.build_estimate(db, user, now)


@router.get("/summary/week", response_model=Week, operation_id="getWeek")
def get_week(
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    return estimate_service.build_week(db, user, now)
