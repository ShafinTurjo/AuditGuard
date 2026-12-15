import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.config import settings


class LoginRateLimiter:
    """In-process sliding window. Use Redis (SRS stack) when running several API workers."""

    def __init__(self) -> None:
        self._fails: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _purge(self, key: str) -> deque[float]:
        q = self._fails[key]
        cutoff = time.monotonic() - settings.LOGIN_WINDOW_SECONDS
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def check(self, key: str) -> None:
        with self._lock:
            if len(self._purge(key)) >= settings.LOGIN_MAX_ATTEMPTS:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again later.")

    def fail(self, key: str) -> None:
        with self._lock:
            self._purge(key).append(time.monotonic())

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._fails.clear()
            else:
                self._fails.pop(key, None)


login_limiter = LoginRateLimiter()
