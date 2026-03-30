"""
Proxy Router - Routes requests to appropriate microservices
"""
import logging
import httpx
from fastapi import APIRouter, Request, Response, HTTPException, Header
from typing import Optional

from config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


async def proxy_request(
    request: Request,
    target_url: str,
    timeout: int = settings.PROXY_TIMEOUT
) -> Response:
    """
    Forward request to target service and return response

    Args:
        request: Original FastAPI request
        target_url: Complete URL to forward to
        timeout: Request timeout in seconds

    Returns:
        Response from target service
    """
    # Get request body
    body = await request.body()

    # Prepare headers (exclude host header)
    headers = dict(request.headers)
    headers.pop("host", None)

    logger.info(f"Proxying {request.method} {request.url.path} -> {target_url}")

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body,
                params=request.query_params
            )

            # Return response with original status code and headers
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.headers.get("content-type")
            )

    except httpx.TimeoutException:
        logger.error(f"Timeout proxying to {target_url}")
        raise HTTPException(status_code=504, detail="Gateway timeout")
    except httpx.RequestError as e:
        logger.error(f"Error proxying to {target_url}: {str(e)}")
        raise HTTPException(status_code=502, detail="Bad gateway")


def get_service_for_path(path: str) -> Optional[str]:
    """
    Determine which service should handle this path

    Args:
        path: Request path (e.g., /api/products/123)

    Returns:
        Service name or None if no match
    """
    for prefix, service in settings.ROUTE_MAPPINGS.items():
        if path.startswith(prefix):
            return service
    return None


def build_target_url(service_name: str, path: str, query_string: str = "") -> str:
    """
    Build complete URL for target service

    Args:
        service_name: Name of service (e.g., "product")
        path: Request path
        query_string: Raw query string

    Returns:
        Complete URL (e.g., http://product-service:8001/api/products/123)
    """
    base_url = settings.SERVICE_URLS.get(service_name)
    if not base_url:
        raise ValueError(f"Unknown service: {service_name}")

    url = f"{base_url}{path}"
    if query_string:
        url = f"{url}?{query_string}"

    return url


@router.api_route(
    "/api/{full_path:path}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
)
async def proxy_api(request: Request, full_path: str):
    """
    Proxy all /api/* requests to appropriate microservice

    This is the main routing endpoint that:
    1. Determines target service based on path
    2. Builds target URL
    3. Forwards request
    4. Returns response
    """
    path = f"/api/{full_path}"

    # Determine target service
    service_name = get_service_for_path(path)
    if not service_name:
        logger.warning(f"No service found for path: {path}")
        raise HTTPException(status_code=404, detail="Service not found")

    # Build target URL
    query_string = str(request.url.query) if request.url.query else ""
    target_url = build_target_url(service_name, path, query_string)

    # Proxy the request
    return await proxy_request(request, target_url)


@router.get("/api/gateway/routes")
async def list_routes(x_admin_key: Optional[str] = Header(None)):
    """
    List all configured routes (admin only)

    Headers:
        X-Admin-Key: Admin API key
    """
    if x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Forbidden")

    return {
        "routes": settings.ROUTE_MAPPINGS,
        "services": settings.SERVICE_URLS,
        "environment": settings.ENVIRONMENT
    }


@router.post("/api/gateway/reload")
async def reload_routes(x_admin_key: Optional[str] = Header(None)):
    """
    Reload routing configuration (admin only)

    In production, this would reload from a config service or database.
    For now, it's a placeholder for future implementation.

    Headers:
        X-Admin-Key: Admin API key
    """
    if x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Forbidden")

    logger.info("Route reload requested (not yet implemented)")

    return {
        "status": "ok",
        "message": "Configuration reload not yet implemented",
        "routes_count": len(settings.ROUTE_MAPPINGS)
    }
