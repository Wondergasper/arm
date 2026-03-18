"""Rate limiting middleware."""
import time
from collections import defaultdict
from typing import Optional

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from arm.config.settings import settings


class RateLimiter:
    """Simple in-memory rate limiter."""

    def __init__(self, requests_per_minute: int = None) -> None:
        """Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute
        """
        self.limit = requests_per_minute or settings.security.rate_limit_per_minute
        self._requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, client_id: str) -> bool:
        """Check if request is allowed.

        Args:
            client_id: Client identifier (IP or user ID)

        Returns:
            True if request is allowed
        """
        now = time.time()
        window_start = now - 60  # 1-minute window

        # Remove old requests
        self._requests[client_id] = [
            ts for ts in self._requests[client_id] if ts > window_start
        ]

        # Check if under limit
        if len(self._requests[client_id]) < self.limit:
            self._requests[client_id].append(now)
            return True

        return False

    def get_remaining(self, client_id: str) -> int:
        """Get remaining requests in current window.

        Args:
            client_id: Client identifier

        Returns:
            Number of remaining requests
        """
        now = time.time()
        window_start = now - 60

        current_count = len(
            [ts for ts in self._requests[client_id] if ts > window_start]
        )
        return max(0, self.limit - current_count)

    def get_reset_time(self, client_id: str) -> float:
        """Get time when rate limit resets.

        Args:
            client_id: Client identifier

        Returns:
            Unix timestamp of reset
        """
        if not self._requests[client_id]:
            return time.time()

        oldest = min(self._requests[client_id])
        return oldest + 60


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware for FastAPI."""

    def __init__(self, app, limiter: Optional[RateLimiter] = None) -> None:
        """Initialize middleware.

        Args:
            app: FastAPI application
            limiter: Rate limiter instance
        """
        super().__init__(app)
        self.limiter = limiter or RateLimiter()

    async def dispatch(self, request: Request, call_next):
        """Process request with rate limiting.

        Args:
            request: Incoming request
            call_next: Next middleware/handler

        Returns:
            Response
        """
        # Get client identifier
        client_id = self._get_client_id(request)

        # Check rate limit
        if not self.limiter.is_allowed(client_id):
            reset_time = self.limiter.get_reset_time(client_id)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after": int(reset_time - time.time()),
                },
                headers={
                    "Retry-After": str(int(reset_time - time.time())),
                    "X-RateLimit-Limit": str(self.limiter.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        # Process request
        response = await call_next(request)

        # Add rate limit headers
        remaining = self.limiter.get_remaining(client_id)
        reset_time = self.limiter.get_reset_time(client_id)

        response.headers["X-RateLimit-Limit"] = str(self.limiter.limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(reset_time))

        return response

    def _get_client_id(self, request: Request) -> str:
        """Get client identifier from request.

        Args:
            request: Incoming request

        Returns:
            Client identifier
        """
        # Try X-Forwarded-For header first
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        # Fall back to client host
        if request.client:
            return request.client.host

        return "unknown"


# Global rate limiter
_limiter: Optional[RateLimiter] = None


def get_rate_limiter() -> RateLimiter:
    """Get or create rate limiter instance."""
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter()
    return _limiter
