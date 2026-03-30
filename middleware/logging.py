"""
Logging Middleware - Request/response logging
"""
import logging
import time
import json
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to log all requests and responses

    Logs:
    - Request method, path, query params
    - Response status code
    - Request duration
    - User information (if authenticated)
    """

    async def dispatch(self, request: Request, call_next):
        # Start timer
        start_time = time.time()

        # Log request
        logger.info(
            f"→ {request.method} {request.url.path}" +
            (f"?{request.url.query}" if request.url.query else "")
        )

        # Process request
        response = await call_next(request)

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Get user info if available
        user_info = ""
        if hasattr(request.state, "user_id") and request.state.user_id:
            user_info = f" [user:{request.state.user_id}]"

        # Log response
        logger.info(
            f"← {request.method} {request.url.path} "
            f"[{response.status_code}] {duration_ms:.2f}ms{user_info}"
        )

        # Add custom headers
        response.headers["X-Request-ID"] = self._get_request_id(request)
        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        return response

    def _get_request_id(self, request: Request) -> str:
        """
        Get or generate request ID

        Uses X-Request-ID header if present, else generates one
        """
        request_id = request.headers.get("X-Request-ID")
        if not request_id:
            # Generate simple request ID (in production, use UUID)
            request_id = f"{int(time.time() * 1000)}"
        return request_id
