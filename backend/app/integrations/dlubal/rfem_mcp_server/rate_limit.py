from __future__ import annotations

import logging
import threading
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("opendesign.rfem_mcp.rate_limit")


class TokenBucket:
    def __init__(self, rate: float, capacity: int):
        self.rate = rate
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_refill = time.monotonic()
        self.lock = threading.Lock()

    def consume(self) -> bool:
        with self.lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
            self.last_refill = now
            if self.tokens < 1.0:
                return False
            self.tokens -= 1.0
            return True


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, requests_per_minute: int):
        super().__init__(app)
        if requests_per_minute <= 0:
            raise ValueError("requests_per_minute must be greater than 0")
        self.requests_per_minute = requests_per_minute
        self.rate = requests_per_minute / 60.0
        self.buckets: dict[str, TokenBucket] = {}
        self.lock = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/favicon.ico"}:
            return await call_next(request)

        key = getattr(request.state, "api_key", "anonymous")
        bucket = self._bucket_for(str(key))
        if not bucket.consume():
            logger.warning("RFEM MCP rate limit exceeded")
            return JSONResponse(
                status_code=429,
                content={
                    "error": (
                        f"Rate limit exceeded. Maximum {self.requests_per_minute} "
                        "requests per minute."
                    )
                },
                headers={"Retry-After": str(max(1, int(60 / self.requests_per_minute)))},
            )
        return await call_next(request)

    def _bucket_for(self, key: str) -> TokenBucket:
        with self.lock:
            if key not in self.buckets:
                self.buckets[key] = TokenBucket(
                    rate=self.rate,
                    capacity=self.requests_per_minute,
                )
            return self.buckets[key]
