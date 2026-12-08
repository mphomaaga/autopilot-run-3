from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.api.deps import get_current_user
from app.clock import get_now
from app.db import get_db
from app.models import User
from app.services import favourites

router = APIRouter(tags=["favourites"])


class TopDrinkOut(BaseModel):
    drink_name: str
    average_stars: float


class MostLoggedOut(BaseModel):
    drink_name: str
    count: int


class FavouritesOut(BaseModel):
    top: list[TopDrinkOut]
    most_logged: MostLoggedOut | None


def top_out(top: list[favourites.TopDrink]) -> list[TopDrinkOut]:
    return [TopDrinkOut(drink_name=t.drink_name, average_stars=t.average_stars) for t in top]


@router.get("/favourites", response_model=FavouritesOut)
def get_favourites(
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> FavouritesOut:
    most = favourites.most_logged(db, user.id, now)
    return FavouritesOut(
        top=top_out(favourites.top_five(db, user.id, now)),
        most_logged=(
            MostLoggedOut(drink_name=most.drink_name, count=most.count) if most else None
        ),
    )
