"""
Rate Limiting Middleware - Protect against abuse
"""
import logging
import time
from collections import defaultdict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Simple in-memory rate limiter using sliding window

    In production, this should use Redis for distributed rate limiting.
    """

    def __init__(self):
        # Store: {identifier: [(timestamp, count), ...]}
        self._requests = defaultdict(list)
        self._cleanup_interval = 60  # Clean up old entries every 60 seconds
        self._last_cleanup = time.time()

    def is_allowed(self, identifier: str, max_requests: int, window_seconds: int) -> bool:
        """
        Check if request is allowed under rate limit

        Args:
            identifier: Unique identifier (IP or user ID)
            max_requests: Maximum requests allowed
            window_seconds: Time window in seconds

        Returns:
            True if request is allowed, False if rate limited
        """
        now = time.time()
        window_start = now - window_seconds

        # Clean up old entries periodically
        if now - self._last_cleanup > self._cleanup_interval:
            self._cleanup_old_entries(window_start)
            self._last_cleanup = now

        # Get requests in current window
        requests = self._requests[identifier]
        requests[:] = [ts for ts in requests if ts > window_start]

        # Check if under limit
        if len(requests) >= max_requests:
            return False

        # Record this request
        requests.append(now)
        return True

    def _cleanup_old_entries(self, cutoff_time: float):
        """Remove entries older than cutoff time"""
        keys_to_delete = []

        for identifier, requests in self._requests.items():
            requests[:] = [ts for ts in requests if ts > cutoff_time]
            if not requests:
                keys_to_delete.append(identifier)

        for key in keys_to_delete:
            del self._requests[key]


# Global rate limiter instance
rate_limiter = RateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce rate limits on API requests

    Rate limits by:
    1. User ID (if authenticated)
    2. IP address (if not authenticated)
    """

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting if disabled
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        # Skip rate limiting for health checks
        if request.url.path.startswith("/health") or request.url.path.startswith("/live") or request.url.path.startswith("/ready"):
            return await call_next(request)

        # Determine identifier (user ID if authenticated, else IP)
        identifier = self._get_identifier(request)

        # Check rate limit
        is_allowed = rate_limiter.is_allowed(
            identifier=identifier,
            max_requests=settings.RATE_LIMIT_REQUESTS,
            window_seconds=settings.RATE_LIMIT_WINDOW
        )

        if not is_allowed:
            logger.warning(f"Rate limit exceeded for {identifier}")
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests. Please try again later.",
                    "retry_after": settings.RATE_LIMIT_WINDOW
                },
                headers={
                    "Retry-After": str(settings.RATE_LIMIT_WINDOW),
                    "X-RateLimit-Limit": str(settings.RATE_LIMIT_REQUESTS),
                    "X-RateLimit-Window": str(settings.RATE_LIMIT_WINDOW)
                }
            )

        response = await call_next(request)

        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(settings.RATE_LIMIT_REQUESTS)
        response.headers["X-RateLimit-Window"] = str(settings.RATE_LIMIT_WINDOW)

        return response

    def _get_identifier(self, request: Request) -> str:
        """
        Get identifier for rate limiting

        Priority:
        1. User ID (if authenticated)
        2. X-Forwarded-For header (if behind proxy)
        3. Direct client IP
        """
        # Try to get user ID from request state (set by AuthMiddleware)
        if hasattr(request.state, "user_id") and request.state.user_id:
            return f"user:{request.state.user_id}"

        # Fall back to IP address
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            # X-Forwarded-For can contain multiple IPs, take the first
            ip = forwarded.split(",")[0].strip()
        else:
            ip = request.client.host if request.client else "unknown"

        return f"ip:{ip}"
