"""Things a user asked Genie to remember. Taste only: diet and allergens live in the profile."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DomainError, not_found
from app.db.models import Preference
from app.domain.views import PreferenceView

MAX_NOTES = 20


def list_notes(db: Session, user_id: int) -> list[PreferenceView]:
    rows = db.scalars(select(Preference).where(Preference.user_id == user_id).order_by(Preference.id))
    return [PreferenceView.model_validate(r, from_attributes=True) for r in rows]


def remember(db: Session, user_id: int, note: str) -> list[PreferenceView]:
    note = " ".join(note.split())[:200]
    if not note:
        raise DomainError("INVALID_INPUT", "There is nothing to remember.", status=422)
    existing = list_notes(db, user_id)
    if note not in [p.note for p in existing]:
        for old in existing[: max(0, len(existing) - MAX_NOTES + 1)]:
            db.execute(delete(Preference).where(Preference.id == old.id))
        db.add(Preference(user_id=user_id, note=note, created_at=clock.now()))
        db.flush()
    return list_notes(db, user_id)


def forget(db: Session, user_id: int, preference_id: int) -> None:
    row = db.get(Preference, preference_id)
    if row is None or row.user_id != user_id:
        raise not_found("PREFERENCE_NOT_FOUND", "No such preference.")
    db.delete(row)
