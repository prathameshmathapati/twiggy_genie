"""A small fixed-window limiter for the unauthenticated endpoints.

Counts live in memory, which suits a single instance. It slows abuse; it is not a firewall.
"""

from threading import Lock
from time import monotonic

from app.core.errors import DomainError

_WINDOW_SECONDS = 60
_lock = Lock()
_hits: dict[str, tuple[float, int]] = {}


def check(key: str, limit: int) -> None:
    now = monotonic()
    with _lock:
        started, count = _hits.get(key, (now, 0))
        if now - started >= _WINDOW_SECONDS:
            started, count = now, 0
        if count >= limit:
            raise DomainError("RATE_LIMITED", "Too many requests. Try again in a minute.", status=429)
        _hits[key] = (started, count + 1)
        if len(_hits) > 10_000:  # drop finished windows so memory stays bounded
            for stale in [k for k, (s, _) in _hits.items() if now - s >= _WINDOW_SECONDS]:
                del _hits[stale]


def reset() -> None:
    with _lock:
        _hits.clear()
