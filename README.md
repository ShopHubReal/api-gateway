# ShopHub API Gateway

The API Gateway is the single entry point for ShopHub's microservices architecture. It handles request routing, authentication, rate limiting, and cross-cutting concerns.

## Architecture

The gateway routes requests to the appropriate backend service based on the URL path:

| Path Prefix | Target Service | Port |
|------------|---------------|------|
| `/api/products/*` | product-service | 8001 |
| `/api/search/*` | search-service | 8002 |
| `/api/inventory/*` | inventory-service | 8003 |
| `/api/orders/*` | order-service | 8004 |
| `/api/payments/*` | payment-service | 8005 |
| `/api/auth/*` | auth-service | 8006 |
| `/api/notifications/*` | notification-service | 8007 |
| `/api/reviews/*` | shophub-legacy | 5000 |
| `/api/designers/*` | shophub-legacy | 5000 |
| `/api/admin/*` | shophub-legacy | 5000 |

## Features

### 1. Request Proxying
- Forwards requests to appropriate microservice
- Preserves headers, query parameters, and request body
- Returns original response with status codes

### 2. Authentication Middleware
- Validates JWT tokens via auth-service
- Adds user information to request state
- Excludes public endpoints (login, register, product browsing)

### 3. Rate Limiting
- In-memory sliding window rate limiter
- Configurable limits (default: 100 requests/minute)
- Per-user or per-IP tracking
- Returns 429 with Retry-After header

### 4. Request Logging
- Logs all incoming requests and responses
- Records request duration and status codes
- Includes user information if authenticated

### 5. CORS Handling
- Configurable allowed origins
- Supports credentials and all HTTP methods

### 6. Health Checks
- `/health` - Simple health check
- `/health/detailed` - Checks all downstream services
- `/ready` - Kubernetes readiness probe
- `/live` - Kubernetes liveness probe

## Local Development

### Prerequisites
- Python 3.11+
- pip

### Setup

1. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create `.env` file:
```bash
# Environment
ENVIRONMENT=development

# Service URLs (adjust for your local setup)
PRODUCT_SERVICE_URL=http://localhost:8001
SEARCH_SERVICE_URL=http://localhost:8002
INVENTORY_SERVICE_URL=http://localhost:8003
ORDER_SERVICE_URL=http://localhost:8004
PAYMENT_SERVICE_URL=http://localhost:8005
AUTH_SERVICE_URL=http://localhost:8006
NOTIFICATION_SERVICE_URL=http://localhost:8007
LEGACY_SERVICE_URL=http://localhost:5000

# JWT Secret (must match auth-service)
JWT_SECRET_KEY=your-secret-key-change-in-production

# Rate limiting
RATE_LIMIT_ENABLED=true
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:8000

# Admin API key
ADMIN_API_KEY=admin-dev-key
```

4. Run the gateway:
```bash
python main.py
```

The gateway will be available at http://localhost:8000

### API Documentation

FastAPI generates interactive API documentation automatically:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Docker

### Build Image
```bash
docker build -t shophub/api-gateway:latest .
```

### Run Container
```bash
docker run -p 8000:8000 \
  -e AUTH_SERVICE_URL=http://auth-service:8006 \
  -e PRODUCT_SERVICE_URL=http://product-service:8001 \
  shophub/api-gateway:latest
```

## Kubernetes Deployment

Example deployment manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-gateway
  namespace: prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api-gateway
  template:
    metadata:
      labels:
        app: api-gateway
    spec:
      containers:
      - name: api-gateway
        image: shophub/api-gateway:latest
        ports:
        - containerPort: 8000
        env:
        - name: ENVIRONMENT
          value: "production"
        - name: AUTH_SERVICE_URL
          value: "http://auth-service:8006"
        - name: PRODUCT_SERVICE_URL
          value: "http://product-service:8001"
        - name: JWT_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: api-gateway-secrets
              key: jwt-secret-key
        livenessProbe:
          httpGet:
            path: /live
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: api-gateway
  namespace: prod
spec:
  selector:
    app: api-gateway
  ports:
  - port: 8000
    targetPort: 8000
  type: LoadBalancer
```

## Configuration

All configuration is via environment variables. See `config.py` for full list of options.

### Key Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `ENVIRONMENT` | `development` | Environment name |
| `RATE_LIMIT_ENABLED` | `true` | Enable/disable rate limiting |
| `RATE_LIMIT_REQUESTS` | `100` | Max requests per window |
| `RATE_LIMIT_WINDOW` | `60` | Rate limit window (seconds) |
| `PROXY_TIMEOUT` | `30` | Proxy request timeout (seconds) |
| `JWT_SECRET_KEY` | (required) | JWT signing secret |
| `ADMIN_API_KEY` | (required) | Admin endpoint API key |

## Management Endpoints

### List Routes (Admin)
```bash
curl -H "X-Admin-Key: your-admin-key" \
  http://localhost:8000/api/gateway/routes
```

### Reload Configuration (Admin)
```bash
curl -X POST -H "X-Admin-Key: your-admin-key" \
  http://localhost:8000/api/gateway/reload
```

## Testing

### Health Check
```bash
curl http://localhost:8000/health
```

### Detailed Health Check
```bash
curl http://localhost:8000/health/detailed
```

### Test Proxying
```bash
# Without auth (public endpoint)
curl http://localhost:8000/api/products

# With auth
curl -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  http://localhost:8000/api/orders
```

## Production Considerations

### Rate Limiting
The current implementation uses in-memory rate limiting, which works for single-instance deployments but doesn't scale across multiple replicas. For production with multiple gateway instances, implement distributed rate limiting using Redis:

```python
# Example Redis-based rate limiter (not implemented yet)
import redis
from redis import Redis

redis_client = Redis.from_url(settings.REDIS_URL)
# Use Redis for distributed rate limit counters
```

### Monitoring
- Log aggregation: Send logs to centralized system (ELK, Splunk)
- Metrics: Add Prometheus metrics for request rates, latencies
- Tracing: Add distributed tracing (OpenTelemetry, Jaeger)

### Security
- Use HTTPS in production
- Rotate JWT secrets regularly
- Implement API key rotation for admin endpoints
- Add request size limits
- Implement IP allowlisting for admin endpoints

### Performance
- Tune worker count based on CPU cores
- Enable HTTP/2 for better performance
- Consider caching frequently accessed routes
- Monitor and optimize proxy timeout values

## Architecture Decisions

### Why FastAPI?
- Async/await for efficient I/O operations
- Type hints and automatic validation
- Auto-generated OpenAPI documentation
- High performance (comparable to Node.js/Go)

### Why Not an Off-the-Shelf Gateway?
While tools like Kong, Nginx, or AWS API Gateway are excellent, a custom gateway provides:
- Full control over routing logic
- Easy integration with auth-service
- Custom middleware for business logic
- Simpler deployment (one less system to manage)
- Python-native for consistency with microservices

### Middleware Order
Middleware is applied in this order:
1. CORS (FastAPI built-in)
2. Logging - Log all requests
3. Rate Limiting - Block excessive requests early
4. Auth - Validate JWT tokens
5. Proxy - Forward to backend services

This order ensures logging happens first, rate limiting prevents abuse before auth checks, and auth happens before proxying.

## Future Enhancements

- [ ] Redis-based distributed rate limiting
- [ ] Circuit breaker pattern for failing services
- [ ] Response caching for GET requests
- [ ] Request/response transformation
- [ ] GraphQL gateway support
- [ ] WebSocket proxying
- [ ] Dynamic route configuration (database-backed)
- [ ] Metrics endpoint (Prometheus format)
- [ ] Request tracing with OpenTelemetry

## Contributing

This is part of the ShopHub microservices migration. For questions or changes, contact the Platform team.

## License

Proprietary - ShopHub Internal Use Only
