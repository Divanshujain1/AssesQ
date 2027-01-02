"""Small in-process rate limiter for local safety.

Staging can replace the counter with Redis; the public API remains the same.
"""

from __future__ import annotations
import time
from collections import defaultdict, deque
from threading import Lock
from app.core.errors import AppError

_events: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def check_rate_limit(identity: str, limit: int = 60, window_seconds: int = 60) -> None:
    now = time.monotonic()
    with _lock:
        events = _events[identity]
        while events and now - events[0] >= window_seconds: events.popleft()
        if len(events) >= limit: raise AppError("rate_limited", "Too many requests; try again later.", 429)
        events.append(now)
