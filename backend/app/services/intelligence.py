"""Transparent, data-driven PM2.5 intelligence endpoints."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.models.air_quality import AirQuality
from app.repositories.air_quality import AirQualityRepository
from app.repositories.station import StationRepository
from app.services.pm25_forecast import (
    ForecastResult,
    ForecastStationNotFoundError,
    ForecastUnavailableError,
    Pm25ForecastService,
)


@dataclass(frozen=True)
class AnomalyResult:
    station_id: int
    observed_at: datetime
    pm25: float
    baseline_pm25: float
    anomaly_score: float
    is_anomaly: bool
    source: str
    is_stale: bool


@dataclass(frozen=True)
class AlertResult:
    id: str
    station_id: int
    severity: str
    message: str
    pm25: float
    observed_at: datetime
    generated_at: datetime
    source: str


@dataclass(frozen=True)
class AttributionFactor:
    feature: str
    contribution: float
    direction: str
    rationale: str


@dataclass(frozen=True)
class AttributionResult:
    station_id: int
    horizon_hours: int
    predicted_pm25: float | None
    factors: tuple[AttributionFactor, ...]
    forecast_available: bool
    source_observed_at: datetime
    source: str


@dataclass(frozen=True)
class BriefResult:
    station_id: int
    generated_at: datetime
    summary: str
    recommendation: str
    data_status: str
    source: str | None
    forecast_available: bool
    forecast_pm25: float | None
    forecast_for: datetime | None


class IntelligenceService:
    """Generate explainable rule/statistical intelligence from stored observations."""

    def __init__(
        self,
        air_quality_repository: AirQualityRepository,
        station_repository: StationRepository,
        forecast_service: Pm25ForecastService,
        *,
        stale_after_minutes: int,
    ) -> None:
        self.air_quality_repository = air_quality_repository
        self.station_repository = station_repository
        self.forecast_service = forecast_service
        self.stale_after_minutes = stale_after_minutes

    async def anomaly(self, station_id: int) -> AnomalyResult:
        station = await self.station_repository.get_by_id(station_id)
        if station is None:
            raise ForecastStationNotFoundError(f"Station {station_id} was not found")
        now = datetime.now(timezone.utc)
        observations = await self.air_quality_repository.get_recent_by_station(
            station_id,
            start_at=now - timedelta(days=30),
        )
        if len(observations) < 7:
            raise ForecastUnavailableError("At least seven PM2.5 observations are required for anomaly scoring")

        contiguous = _trailing_contiguous_observations(observations)
        if len(contiguous) < 7:
            raise ForecastUnavailableError(
                "Anomaly scoring requires seven consecutive live observations; "
                "historical gaps are not bridged"
            )
        latest = contiguous[-1]
        prior = [float(item.pm25) for item in contiguous[-25:-1] if item.pm25 is not None]
        if len(prior) < 6:
            raise ForecastUnavailableError("At least six prior PM2.5 observations are required for anomaly scoring")
        baseline = sum(prior) / len(prior)
        variance = sum((value - baseline) ** 2 for value in prior) / len(prior)
        standard_deviation = math.sqrt(variance)
        score = 0.0 if standard_deviation == 0 else (float(latest.pm25) - baseline) / standard_deviation
        observed_at = _aware(latest.recorded_at)
        age_minutes = (now - observed_at).total_seconds() / 60
        return AnomalyResult(
            station_id=station_id,
            observed_at=observed_at,
            pm25=float(latest.pm25),
            baseline_pm25=round(baseline, 2),
            anomaly_score=round(score, 3),
            is_anomaly=abs(score) >= 2.5,
            source=latest.source,
            is_stale=age_minutes > self.stale_after_minutes,
        )

    async def alerts(self, station_id: int | None = None) -> list[AlertResult]:
        records = await self.air_quality_repository.get_latest(station_id=station_id)
        now = datetime.now(timezone.utc)
        results: list[AlertResult] = []
        for record in records:
            observed_at = _aware(record.recorded_at)
            if (now - observed_at).total_seconds() / 60 > self.stale_after_minutes:
                continue
            severity = _severity(float(record.pm25))
            if severity is None:
                continue
            results.append(
                AlertResult(
                    id=f"pm25-{record.station_id}-{observed_at.isoformat()}",
                    station_id=record.station_id,
                    severity=severity,
                    message=_alert_message(float(record.pm25), severity),
                    pm25=float(record.pm25),
                    observed_at=observed_at,
                    generated_at=now,
                    source=record.source,
                )
            )
        return results

    async def attribution(self, station_id: int, horizon_hours: int) -> AttributionResult:
        latest = await self.air_quality_repository.get_freshness_record(station_id=station_id)
        if latest is None:
            raise ForecastStationNotFoundError(f"Station {station_id} has no PM2.5 observations")
        now = datetime.now(timezone.utc)
        observations = await self.air_quality_repository.get_recent_by_station(
            station_id,
            start_at=now - timedelta(days=8),
        )
        factors = _heuristic_factors(observations)
        forecast: ForecastResult | None = None
        try:
            forecast = await self.forecast_service.forecast(station_id)
        except ForecastUnavailableError:
            pass
        point = None
        if forecast is not None:
            point = next(item for item in forecast.forecasts if item.horizon_hours == horizon_hours)
        return AttributionResult(
            station_id=station_id,
            horizon_hours=horizon_hours,
            predicted_pm25=None if point is None else point.predicted_pm25,
            factors=tuple(factors),
            forecast_available=point is not None,
            source_observed_at=_aware(latest.recorded_at),
            source=latest.source,
        )

    async def brief(self, station_id: int) -> BriefResult:
        latest = await self.air_quality_repository.get_freshness_record(station_id=station_id)
        if latest is None:
            if await self.station_repository.get_by_id(station_id) is None:
                raise ForecastStationNotFoundError(f"Station {station_id} was not found")
            return BriefResult(
                station_id=station_id,
                generated_at=datetime.now(timezone.utc),
                summary="Belum ada observasi PM2.5 untuk stasiun ini.",
                recommendation="Tunggu ingestion data sebelum memakai ringkasan kualitas udara.",
                data_status="no_data",
                source=None,
                forecast_available=False,
                forecast_pm25=None,
                forecast_for=None,
            )

        now = datetime.now(timezone.utc)
        observed_at = _aware(latest.recorded_at)
        stale = (now - observed_at).total_seconds() / 60 > self.stale_after_minutes
        forecast: ForecastResult | None = None
        try:
            forecast = await self.forecast_service.forecast(station_id)
        except ForecastUnavailableError:
            pass
        point = None if forecast is None else next(item for item in forecast.forecasts if item.horizon_hours == 24)
        if stale:
            summary = (
                f"PM2.5 terakhir {float(latest.pm25):.1f} µg/m³, tetapi observasi "
                f"pada {observed_at.isoformat()} sudah tidak fresh."
            )
            recommendation = "Gunakan data ini hanya sebagai riwayat sampai ingestion live berhasil memperbarui stasiun."
        else:
            summary = f"PM2.5 terbaru {float(latest.pm25):.1f} µg/m³ dari {latest.source}."
            recommendation = _recommendation(float(latest.pm25))
        return BriefResult(
            station_id=station_id,
            generated_at=now,
            summary=summary,
            recommendation=recommendation,
            data_status="stale" if stale else "fresh",
            source=latest.source,
            forecast_available=point is not None,
            forecast_pm25=None if point is None else point.predicted_pm25,
            forecast_for=None if point is None else point.forecast_for,
        )


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _severity(pm25: float) -> str | None:
    if pm25 >= 125:
        return "critical"
    if pm25 >= 55:
        return "high"
    if pm25 >= 35:
        return "medium"
    return None


def _alert_message(pm25: float, severity: str) -> str:
    return f"PM2.5 {pm25:.1f} µg/m³ memenuhi ambang alert {severity}."


def _recommendation(pm25: float) -> str:
    if pm25 >= 125:
        return "Kurangi aktivitas luar ruang yang berat dan pantau pembaruan kualitas udara."
    if pm25 >= 55:
        return "Pertimbangkan mengurangi aktivitas luar ruang yang berkepanjangan."
    if pm25 >= 35:
        return "Kelompok sensitif sebaiknya mempertimbangkan paparan luar ruang yang lebih singkat."
    return "Kondisi relatif lebih baik; tetap pantau perubahan PM2.5 berikutnya."


def _heuristic_factors(observations: list[AirQuality]) -> list[AttributionFactor]:
    latest = observations[-1]
    values = [float(item.pm25) for item in observations if item.pm25 is not None]
    recent = values[-25:]
    baseline = sum(recent[:-1]) / len(recent[:-1]) if len(recent) >= 2 else float(latest.pm25)
    lag6 = values[-7] if len(values) >= 7 else baseline
    pm25_delta = float(latest.pm25) - baseline
    trend_delta = float(latest.pm25) - lag6
    pm10_ratio = (
        float(latest.pm10) / max(float(latest.pm25), 1)
        if latest.pm10 is not None
        else 1.0
    )
    return [
        _factor("pm25_vs_recent_baseline", pm25_delta / max(baseline, 10), "PM2.5 dibanding rerata 24 observasi sebelumnya."),
        _factor("pm25_trend_6_observations", trend_delta / 25, "Perubahan PM2.5 terhadap enam observasi sebelumnya."),
        _factor("pm10_to_pm25_ratio", (pm10_ratio - 1) / 2, "Rasio PM10 terhadap PM2.5 pada observasi terbaru."),
    ]


def _trailing_contiguous_observations(
    observations: list[AirQuality],
) -> list[AirQuality]:
    """Keep only the trailing sequence whose observation gaps are at most one hour."""
    if not observations:
        return []
    contiguous = [observations[-1]]
    for observation in reversed(observations[:-1]):
        newer = contiguous[-1]
        gap = _aware(newer.recorded_at) - _aware(observation.recorded_at)
        if gap > timedelta(hours=1):
            break
        contiguous.append(observation)
    return list(reversed(contiguous))


def _factor(feature: str, contribution: float, rationale: str) -> AttributionFactor:
    bounded = max(-1.0, min(1.0, contribution))
    direction = "neutral"
    if bounded > 0.05:
        direction = "increases_risk"
    elif bounded < -0.05:
        direction = "decreases_risk"
    return AttributionFactor(feature, round(bounded, 3), direction, rationale)
