import logging
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.cache import close_redis, consume_rate_limit, initialise_redis
from app.core.config import settings
from app.core.observability import configure_logging
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Release async connections cleanly when the API process stops."""
    settings.validate_production_security()
    configure_logging()
    await initialise_redis()
    try:
        yield
    finally:
        await close_redis()
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description="AI-Powered Air Intelligence Platform",
    version=settings.app_version,
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip() for origin in settings.frontend_origin.split(",") if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
    expose_headers=[
        "X-Request-ID",
        "X-Process-Time-Ms",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
    ],
)


@app.middleware("http")
async def observe_and_limit_requests(request: Request, call_next):
    """Attach request telemetry and bounded per-client rate-limit headers."""
    started_at = time.perf_counter()
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    rate_limit = None
    if request.method != "OPTIONS" and request.url.path not in {
        "/health",
        "/api/health",
    }:
        client_identifier = request.client.host if request.client else "unknown"
        rate_limit = await consume_rate_limit(client_identifier)
        if rate_limit is not None and not rate_limit.allowed:
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Try again after the reset time."
                },
            )
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)

    duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = str(duration_ms)
    if rate_limit is not None:
        response.headers["X-RateLimit-Limit"] = str(rate_limit.limit)
        response.headers["X-RateLimit-Remaining"] = str(rate_limit.remaining)
        response.headers["X-RateLimit-Reset"] = str(rate_limit.reset_at)
    logger.info(
        "request_completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


app.include_router(
    api_router,
    prefix="/api",
)


@app.get("/")
def root():
    return {
        "message": "AERIS API is running",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }
