from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.models import Drink, User


def list_drinks(db: DbSession, user: User) -> list[Drink]:
    """The catalogue plus the user's own custom drinks: name A to Z ignoring case, then id."""
    drinks = db.scalars(
        select(Drink).where(or_(Drink.owner_id.is_(None), Drink.owner_id == user.id))
    ).all()
    return sorted(drinks, key=lambda d: (d.name.casefold(), d.id))


def create_drink(db: DbSession, user: User, name: str, serving_ml: int, caffeine_mg: int) -> Drink:
    """Save a custom drink for this user, as mg per 100 ml, unrounded."""
    drink = Drink(
        owner_id=user.id,
        name=name,
        caffeine_mg_per_100ml=caffeine_mg * 100 / serving_ml,
        preset_sizes_ml=[serving_ml],
    )
    db.add(drink)
    db.commit()
    return drink
