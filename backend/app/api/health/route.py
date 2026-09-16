from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.health.schema import DependencyHealth, HealthResponse
from app.core.cache import redis_is_healthy
from app.core.config import settings
from app.db.session import engine

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse)
async def health_check(response: Response) -> HealthResponse:
    """Return readiness of the API's database and Redis dependencies."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        database = DependencyHealth(status="healthy")
    except SQLAlchemyError:
        database = DependencyHealth(status="unavailable")

    redis_healthy = await redis_is_healthy()
    redis = DependencyHealth(
        status=(
            "disabled"
            if redis_healthy is None
            else "healthy"
            if redis_healthy
            else "unavailable"
        )
    )
    overall_status = (
        "healthy"
        if database.status == "healthy" and redis.status != "unavailable"
        else "degraded"
    )
    if overall_status == "degraded":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=database,
        redis=redis,
    )
