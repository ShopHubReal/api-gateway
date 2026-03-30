"""
Authentication Middleware - JWT validation
"""
import logging
import httpx
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from config import settings

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate JWT tokens on protected routes

    Extracts Bearer token from Authorization header and validates
    with auth-service. Adds user info to request state.
    """

    async def dispatch(self, request: Request, call_next):
        # Skip authentication for excluded paths
        if self._is_excluded_path(request.url.path):
            return await call_next(request)

        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing authentication token"}
            )

        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid authentication header format"}
            )

        token = auth_header[7:]  # Remove "Bearer " prefix

        # Validate token with auth-service
        validation_result = await self._validate_token(token)

        if not validation_result["valid"]:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or expired token"}
            )

        # Add user info to request state
        request.state.user_id = validation_result.get("user_id")
        request.state.user_role = validation_result.get("role")
        request.state.user_email = validation_result.get("email")

        logger.debug(f"Authenticated user: {request.state.user_id} ({request.state.user_role})")

        return await call_next(request)

    def _is_excluded_path(self, path: str) -> bool:
        """Check if path is excluded from authentication"""
        for excluded in settings.AUTH_EXCLUDED_PATHS:
            # Support both exact match and prefix match
            if path == excluded or path.startswith(excluded + "/"):
                return True
        return False

    async def _validate_token(self, token: str) -> dict:
        """
        Validate JWT token with auth-service

        Args:
            token: JWT token string

        Returns:
            Validation result dict with keys: valid, user_id, role, email
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.post(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/validate",
                    json={"token": token}
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    logger.warning(f"Token validation failed: {response.status_code}")
                    return {"valid": False}

        except httpx.TimeoutException:
            logger.error("Timeout validating token with auth-service")
            return {"valid": False}
        except httpx.RequestError as e:
            logger.error(f"Error validating token: {str(e)}")
            return {"valid": False}
