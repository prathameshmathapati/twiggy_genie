import hashlib
import json
import shutil

import pytest
from sqlalchemy import func, select

from app.db.base import unit_of_work
from app.db.models import Dish, Restaurant
from scripts.import_dataset import DEFAULT_DATA_DIR, DatasetError, import_dataset


def _counts():
    with unit_of_work() as db:
        return tuple(db.scalar(select(func.count()).select_from(m)) for m in (Restaurant, Dish))


def _fingerprint():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in DEFAULT_DATA_DIR.iterdir()}


def test_import_is_complete_repeatable_and_leaves_sources_alone():
    before = _fingerprint()
    assert import_dataset() == {"restaurants": 120, "dishes": 3000}
    assert import_dataset() == {"restaurants": 120, "dishes": 3000}
    assert _counts() == (120, 3000)
    assert _fingerprint() == before


@pytest.mark.parametrize(
    "change",
    [
        {"price": -5},
        {"veg_type": "vegan"},
        {"allergens": ["mystery"]},
        {"restaurant_id": "R999"},
        {"id": "D0002"},  # duplicate
    ],
)
def test_one_bad_record_aborts_without_writing(tmp_path, change):
    for name in ("restaurants.json", "dishes.json"):
        shutil.copy(DEFAULT_DATA_DIR / name, tmp_path / name)
    dishes = json.loads((tmp_path / "dishes.json").read_text(encoding="utf-8"))
    dishes[0] |= {"name": "Changed Name"} | change
    (tmp_path / "dishes.json").write_text(json.dumps(dishes), encoding="utf-8")

    with pytest.raises(DatasetError) as error:
        import_dataset(tmp_path)

    assert error.value.errors
    with unit_of_work() as db:
        assert db.get(Dish, "D0001").name == "Mysore Masala Dosa"
