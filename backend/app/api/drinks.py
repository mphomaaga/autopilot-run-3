from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session as DbSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models import Drink, User
from app.services import drinks

router = APIRouter(tags=["drinks"])


class NewDrink(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    serving_ml: Annotated[int, Field(strict=True, ge=1, le=2000)]
    caffeine_mg: Annotated[int, Field(strict=True, ge=1, le=1000)]


class DrinkOut(BaseModel):
    id: int
    name: str
    is_custom: bool
    caffeine_mg_per_100ml: float
    preset_sizes_ml: list[int]


def _drink_out(drink: Drink) -> DrinkOut:
    return DrinkOut(
        id=drink.id,
        name=drink.name,
        is_custom=drink.owner_id is not None,
        caffeine_mg_per_100ml=drink.caffeine_mg_per_100ml,
        preset_sizes_ml=list(drink.preset_sizes_ml),
    )


@router.get("/drinks", response_model=list[DrinkOut])
def list_drinks(
    user: User = Depends(get_current_user), db: DbSession = Depends(get_db)
) -> list[DrinkOut]:
    return [_drink_out(d) for d in drinks.list_drinks(db, user)]


@router.post("/drinks", status_code=201, response_model=DrinkOut)
def create_drink(
    body: NewDrink,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
) -> DrinkOut:
    return _drink_out(
        drinks.create_drink(db, user, body.name, body.serving_ml, body.caffeine_mg)
    )
