"""
Health Check Router - Aggregate health from all services
"""
import logging
import httpx
import asyncio
from fastapi import APIRouter
from typing import Dict, Any
from datetime import datetime

from config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


async def check_service_health(service_name: str, service_url: str) -> Dict[str, Any]:
    """
    Check health of a single service

    Args:
        service_name: Name of service
        service_url: Base URL of service

    Returns:
        Health status dict
    """
    health_url = f"{service_url}/health"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(health_url)

            return {
                "service": service_name,
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "response_time_ms": response.elapsed.total_seconds() * 1000,
                "status_code": response.status_code
            }
    except httpx.TimeoutException:
        return {
            "service": service_name,
            "status": "timeout",
            "error": "Request timeout"
        }
    except httpx.RequestError as e:
        return {
            "service": service_name,
            "status": "unreachable",
            "error": str(e)
        }


@router.get("/health")
async def health_check():
    """
    Gateway health check (simple)

    Returns 200 if gateway is alive (doesn't check downstream services)
    """
    return {
        "status": "healthy",
        "service": "api-gateway",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/health/detailed")
async def detailed_health_check():
    """
    Detailed health check - Check all downstream services

    Returns health status of gateway and all microservices.
    Useful for monitoring systems to track service availability.
    """
    logger.info("Running detailed health check on all services")

    # Check all services concurrently
    tasks = [
        check_service_health(name, url)
        for name, url in settings.SERVICE_URLS.items()
    ]

    service_healths = await asyncio.gather(*tasks)

    # Determine overall status
    all_healthy = all(
        result["status"] == "healthy"
        for result in service_healths
    )

    return {
        "status": "healthy" if all_healthy else "degraded",
        "service": "api-gateway",
        "timestamp": datetime.utcnow().isoformat(),
        "services": service_healths,
        "summary": {
            "total": len(service_healths),
            "healthy": sum(1 for s in service_healths if s["status"] == "healthy"),
            "unhealthy": sum(1 for s in service_healths if s["status"] != "healthy")
        }
    }


@router.get("/ready")
async def readiness_check():
    """
    Kubernetes readiness probe

    Returns 200 if gateway is ready to accept traffic
    """
    return {"status": "ready"}


@router.get("/live")
async def liveness_check():
    """
    Kubernetes liveness probe

    Returns 200 if gateway process is alive
    """
    return {"status": "alive"}
