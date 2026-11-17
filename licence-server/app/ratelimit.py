"""A small in-process sliding-window rate limiter. Run the API as a single process."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

_SWEEP_ABOVE = 10_000  # distinct keys held before idle ones are dropped


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> bool:
        """Record one event for key. Returns False when key is already at its limit."""
        if self.limit <= 0:
            return True
        now = self._clock()
        with self._lock:
            events = self._events.setdefault(key, deque())
            self._trim(events, now)
            if len(events) >= self.limit:
                return False
            events.append(now)
            if len(self._events) > _SWEEP_ABOVE:
                self._sweep(now)
            return True

    def blocked(self, key: str) -> bool:
        """True when key is at its limit. Records nothing."""
        if self.limit <= 0:
            return False
        now = self._clock()
        with self._lock:
            events = self._events.get(key)
            if events is None:
                return False
            self._trim(events, now)
            return len(events) >= self.limit

    def _trim(self, events: deque[float], now: float) -> None:
        while events and now - events[0] >= self.window:
            events.popleft()

    def _sweep(self, now: float) -> None:
        for key in list(self._events):
            events = self._events[key]
            self._trim(events, now)
            if not events:
                del self._events[key]
