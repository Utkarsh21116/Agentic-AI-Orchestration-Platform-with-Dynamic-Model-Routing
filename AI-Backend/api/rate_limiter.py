from collections import defaultdict, deque
import os
from threading import Lock
import time

from fastapi import HTTPException, Request


class SlidingWindowRateLimiter:
    """In-memory per-IP sliding-window rate limiter for public demo endpoints."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 3600):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def configure(self, max_requests: int, window_seconds: int) -> None:
        with self._lock:
            self.max_requests = max_requests
            self.window_seconds = window_seconds

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._hits[client_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please wait before sending more requests.",
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)


def get_client_ip(request: Request) -> str:
    """Extract client IP, honoring X-Forwarded-For behind reverse proxies."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


chat_rate_limiter = SlidingWindowRateLimiter(
    max_requests=int(os.getenv("RATE_LIMIT_REQUESTS", "20")),
    window_seconds=int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "3600")),
)
