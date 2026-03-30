"""
Configuration settings for API Gateway
Loads from environment variables with sensible defaults
"""
import os
from typing import List, Dict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Environment
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    # Service URLs - Internal communication (Kubernetes service names)
    SERVICE_URLS: Dict[str, str] = {
        "product": os.getenv("PRODUCT_SERVICE_URL", "http://product-service:8001"),
        "search": os.getenv("SEARCH_SERVICE_URL", "http://search-service:8002"),
        "inventory": os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8003"),
        "order": os.getenv("ORDER_SERVICE_URL", "http://order-service:8004"),
        "payment": os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8005"),
        "auth": os.getenv("AUTH_SERVICE_URL", "http://auth-service:8006"),
        "notification": os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8007"),
        "legacy": os.getenv("LEGACY_SERVICE_URL", "http://shophub-legacy:5000")
    }

    # Route mappings: path prefix -> service name
    ROUTE_MAPPINGS: Dict[str, str] = {
        "/api/products": "product",
        "/api/search": "search",
        "/api/inventory": "inventory",
        "/api/orders": "order",
        "/api/payments": "payment",
        "/api/auth": "auth",
        "/api/notifications": "notification",
        "/api/reviews": "legacy",
        "/api/designers": "legacy",
        "/api/admin": "legacy",
    }

    # Auth settings
    AUTH_SERVICE_URL: str = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8006")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-secret-key-change-in-production")

    # Excluded paths (no authentication required)
    AUTH_EXCLUDED_PATHS: List[str] = [
        "/health",
        "/api/gateway/routes",
        "/api/auth/login",
        "/api/auth/register",
        "/api/products",  # Public product browsing
        "/api/search",    # Public search
        "/docs",
        "/redoc",
        "/openapi.json"
    ]

    # Rate limiting
    RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
    RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "100"))
    RATE_LIMIT_WINDOW: int = int(os.getenv("RATE_LIMIT_WINDOW", "60"))  # seconds

    # CORS settings
    CORS_ORIGINS: List[str] = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:8000"
    ).split(",")

    # Proxy settings
    PROXY_TIMEOUT: int = int(os.getenv("PROXY_TIMEOUT", "30"))  # seconds

    # Admin API key (for management endpoints)
    ADMIN_API_KEY: str = os.getenv("ADMIN_API_KEY", "admin-dev-key-change-in-production")

    class Config:
        env_file = ".env"


# Global settings instance
settings = Settings()
