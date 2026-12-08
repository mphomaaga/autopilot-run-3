"""Seed the drink catalogue: ``python -m app.seed``.

WARNING: the caffeine figures below are NOT verified. They are commonly
published figures written down from general knowledge during the design, not
looked up. A human must check them against product labels before launch.

Safe to run again: catalogue drinks (owner_id is null) are found by name,
missing ones are added, and the caffeine and sizes of existing ones are
corrected. Custom drinks, log entries and users are never touched.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Drink

# (name, mg per 100 ml, preset sizes in ml with the default first)
CATALOGUE: list[tuple[str, float, list[int]]] = [
    ("Red Bull", 32, [250, 355, 473]),
    ("Monster Energy", 32, [500]),
    ("Monster Ultra", 30, [500]),
    ("Score Energy", 32, [500]),
    ("Dragon Energy", 32, [500]),
    ("Play Energy", 32, [500]),
    ("Switch Energy", 32, [500]),
    ("Coke", 9.6, [300, 440, 500]),
    ("Coke Zero", 9.6, [300, 440, 500]),
    ("Pepsi", 10.7, [330, 440, 500]),
    ("Filter coffee", 40, [250, 350]),
    ("Instant coffee", 26, [250, 350]),
    ("Espresso", 212, [30, 60]),
    ("Americano", 25, [250, 350]),
    ("Cappuccino", 25, [250, 350]),
    ("Latte", 18, [350, 250]),
    ("Flat white", 64, [200]),
    ("Cold brew coffee", 43, [350, 250]),
    ("Black tea", 20, [250, 350]),
    ("Green tea", 12, [250, 350]),
]


def seed_catalogue(db: Session) -> None:
    existing = {
        d.name: d for d in db.scalars(select(Drink).where(Drink.owner_id.is_(None)))
    }
    for name, mg, sizes in CATALOGUE:
        drink = existing.get(name)
        if drink is None:
            db.add(
                Drink(
                    owner_id=None,
                    name=name,
                    caffeine_mg_per_100ml=mg,
                    preset_sizes_ml=list(sizes),
                )
            )
        else:
            if drink.caffeine_mg_per_100ml != mg:
                drink.caffeine_mg_per_100ml = mg
            if drink.preset_sizes_ml != sizes:
                drink.preset_sizes_ml = list(sizes)
    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed_catalogue(db)


if __name__ == "__main__":
    main()
