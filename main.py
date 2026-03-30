"""
API Gateway - Main Entry Point
FastAPI application that routes requests to microservices
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import proxy, health
from middleware.auth import AuthMiddleware
from middleware.rate_limit import RateLimitMiddleware
from middleware.logging import LoggingMiddleware
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="ShopHub API Gateway",
    version="1.0.0",
    description="Single entry point for ShopHub microservices architecture"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom middleware (order matters: logging -> rate limit -> auth)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(AuthMiddleware)

# Include routers
app.include_router(health.router, tags=["health"])
app.include_router(proxy.router, tags=["proxy"])


@app.on_event("startup")
async def startup():
    logger.info("=" * 50)
    logger.info("ShopHub API Gateway starting up...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Service URLs configured: {len(settings.SERVICE_URLS)}")
    logger.info("=" * 50)


@app.on_event("shutdown")
async def shutdown():
    logger.info("ShopHub API Gateway shutting down...")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
