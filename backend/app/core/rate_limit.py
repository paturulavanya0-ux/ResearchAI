"""Lightweight in-memory sliding-window rate limiter."""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Thread-safe sliding window rate limiter keyed by client IP and bucket."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, bucket: str = "default", limit: int | None = None) -> None:
        now = time.monotonic()
        max_req = limit or self.max_requests
        cutoff = now - self.window_seconds
        composite = (bucket, key)
        with self._lock:
            q = self._buckets[composite]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_req:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait a moment before retrying.",
                )
            q.append(now)


rate_limiter = RateLimiter()


def enforce_rate_limit(request: Request, bucket: str = "api", limit: int | None = None) -> None:
    """FastAPI dependency helper for endpoint rate limiting."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(client_ip, bucket=bucket, limit=limit)
