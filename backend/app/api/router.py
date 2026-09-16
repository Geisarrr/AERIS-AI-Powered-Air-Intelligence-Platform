from fastapi import APIRouter

from app.api.air_quality.route import router as air_quality_router
from app.api.alerts.route import router as alerts_router
from app.api.anomaly.route import router as anomaly_router
from app.api.attribution.route import router as attribution_router
from app.api.auth.route import router as auth_router
from app.api.brief.route import router as brief_router
from app.api.forecast.route import router as forecast_router
from app.api.health.route import router as health_router
from app.api.historical.route import router as historical_router
from app.api.stations.route import router as stations_router
from app.api.users.route import router as users_router

api_router = APIRouter()

api_router.include_router(stations_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(air_quality_router)
api_router.include_router(historical_router)
api_router.include_router(forecast_router)
api_router.include_router(anomaly_router)
api_router.include_router(attribution_router)
api_router.include_router(alerts_router)
api_router.include_router(brief_router)
api_router.include_router(health_router)
