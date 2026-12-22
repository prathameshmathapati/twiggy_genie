"""Load restaurants and dishes into the database. Safe to run repeatedly.

    python -m scripts.import_dataset [--data ../twiggy_genie_v1]

Every record is validated before anything is written; one bad record aborts the import.
The source files are only read.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.base import unit_of_work
from app.db.models import Dish, Restaurant
from app.domain.guardrails import ALLERGENS

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "twiggy_genie_v1"


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RestaurantIn(_Record):
    id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    city: str
    cuisine: str
    description: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: float = Field(ge=0, le=5)
    open_hours: str
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishIn(_Record):
    id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str
    name: str = Field(min_length=1)
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[Literal[ALLERGENS]]
    price: int = Field(gt=0)
    prep_minutes: int = Field(ge=0)
    rating: float = Field(ge=0, le=5)


class DatasetError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} invalid record(s)")
        self.errors = errors


def _parse(path: Path, model: type[_Record], errors: list[str]) -> list[_Record]:
    records = []
    for index, raw in enumerate(json.loads(path.read_text(encoding="utf-8"))):
        try:
            records.append(model.model_validate(raw))
        except ValidationError as exc:
            label = raw.get("id", f"#{index}") if isinstance(raw, dict) else f"#{index}"
            problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            errors.append(f"{path.name} {label}: {problems}")
    duplicates = [i for i, n in Counter(r.id for r in records).items() if n > 1]
    errors.extend(f"{path.name}: duplicate id {i}" for i in duplicates)
    return records


def load(data_dir: Path) -> tuple[list[RestaurantIn], list[DishIn]]:
    errors: list[str] = []
    restaurants = _parse(data_dir / "restaurants.json", RestaurantIn, errors)
    dishes = _parse(data_dir / "dishes.json", DishIn, errors)
    known = {r.id for r in restaurants}
    errors.extend(
        f"dishes.json {d.id}: unknown restaurant {d.restaurant_id}"
        for d in dishes
        if d.restaurant_id not in known
    )
    if errors:
        raise DatasetError(errors)
    return restaurants, dishes


def import_dataset(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, int]:
    restaurants, dishes = load(data_dir)
    with unit_of_work() as db:
        for model, records in ((Restaurant, restaurants), (Dish, dishes)):
            statement = insert(model).values([r.model_dump() for r in records])
            db.execute(
                statement.on_conflict_do_update(
                    index_elements=["id"],
                    set_={c.name: statement.excluded[c.name] for c in model.__table__.columns if c.name != "id"},
                )
            )
        counts = {}
        for name, model, records in (("restaurants", Restaurant, restaurants), ("dishes", Dish, dishes)):
            stored = db.scalar(select(func.count()).select_from(model).where(model.id.in_([r.id for r in records])))
            if stored != len(records):
                raise DatasetError([f"{name}: expected {len(records)} rows, found {stored}"])
            counts[name] = stored
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()
    try:
        counts = import_dataset(args.data)
    except DatasetError as exc:
        print(f"Import aborted: {exc}", file=sys.stderr)
        for line in exc.errors[:20]:
            print(f"  {line}", file=sys.stderr)
        return 1
    print(f"Imported and verified {counts['restaurants']} restaurants and {counts['dishes']} dishes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
