"""Single source of "now", so tests can move time without sleeping."""

from datetime import datetime, timedelta, timezone

_offset = timedelta()


def now() -> datetime:
    return datetime.now(timezone.utc) + _offset


def advance(seconds: float) -> None:
    global _offset
    _offset += timedelta(seconds=seconds)


def reset() -> None:
    global _offset
    _offset = timedelta()
