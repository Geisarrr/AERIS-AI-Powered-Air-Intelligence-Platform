"""Small Redis helpers for cache, rate limiting, and readiness checks.

Redis is an optimisation and edge-control dependency: a Redis outage must not
take the air-quality API down. Every helper therefore logs and fails open.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any

from redis.asyncio import Redis, from_url
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)

CACHE_PREFIX = "aeris"
_redis: Redis | None = None


@dataclass(frozen=True)
class RateLimitResult:
    """Outcome and headers for one fixed-window rate-limit check."""

    allowed: bool
    limit: int
    remaining: int
    reset_at: int


async def initialise_redis() -> None:
    """Connect to Redis once during application startup, without hard failure."""
    global _redis
    if not settings.cache_enabled and not settings.rate_limit_enabled:
        return
    client = from_url(settings.redis_url, decode_responses=True, encoding="utf-8")
    try:
        await client.ping()
    except RedisError:
        logger.warning("redis_unavailable_at_startup", exc_info=True)
        await client.aclose()
        return
    _redis = client
    logger.info("redis_connected")


async def close_redis() -> None:
    """Release the shared Redis connection pool."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


def redis_client() -> Redis | None:
    """Return the ready Redis client, or None when Redis is unavailable."""
    return _redis


def _cache_key(namespace: str, value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, default=str, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    return f"{CACHE_PREFIX}:cache:{namespace}:{digest}"


async def get_cached_json(namespace: str, key_data: Any) -> Any | None:
    """Read a JSON-serialisable cached response, bypassing failed Redis safely."""
    if not settings.cache_enabled or (client := redis_client()) is None:
        return None
    try:
        value = await client.get(_cache_key(namespace, key_data))
        return None if value is None else json.loads(value)
    except (RedisError, json.JSONDecodeError):
        logger.warning("redis_cache_get_failed", exc_info=True)
        return None


async def set_cached_json(
    namespace: str,
    key_data: Any,
    value: Any,
    *,
    ttl_seconds: int | None = None,
) -> None:
    """Store a JSON response when caching is enabled and Redis is available."""
    if not settings.cache_enabled or (client := redis_client()) is None:
        return
    try:
        await client.set(
            _cache_key(namespace, key_data),
            json.dumps(value, default=str, separators=(",", ":")),
            ex=ttl_seconds or settings.cache_default_ttl_seconds,
        )
    except (RedisError, TypeError, ValueError):
        logger.warning("redis_cache_set_failed", exc_info=True)


async def invalidate_cache_namespace(namespace: str) -> None:
    """Invalidate all entries for a bounded cache namespace."""
    if (client := redis_client()) is None:
        return
    try:
        cursor = 0
        pattern = f"{CACHE_PREFIX}:cache:{namespace}:*"
        while True:
            cursor, keys = await client.scan(cursor=cursor, match=pattern, count=100)
            if keys:
                await client.delete(*keys)
            if cursor == 0:
                return
    except RedisError:
        logger.warning("redis_cache_invalidation_failed", exc_info=True)


async def consume_rate_limit(client_identifier: str) -> RateLimitResult | None:
    """Apply a Redis fixed-window limit, returning None when enforcement is off."""
    if not settings.rate_limit_enabled or (client := redis_client()) is None:
        return None

    now = time.time()
    window = settings.rate_limit_window_seconds
    window_start = int(now // window) * window
    reset_at = window_start + window
    key = f"{CACHE_PREFIX}:rate-limit:{client_identifier}:{window_start}"
    try:
        count = await client.incr(key)
        if count == 1:
            await client.expire(key, max(1, reset_at - int(now)))
    except RedisError:
        logger.warning("redis_rate_limit_failed", exc_info=True)
        return None

    limit = settings.rate_limit_requests
    return RateLimitResult(
        allowed=count <= limit,
        limit=limit,
        remaining=max(0, limit - count),
        reset_at=reset_at,
    )


async def redis_is_healthy() -> bool | None:
    """Return Redis health; None deliberately represents a disabled dependency."""
    if not settings.cache_enabled and not settings.rate_limit_enabled:
        return None
    if (client := redis_client()) is None:
        return False
    try:
        return bool(await client.ping())
    except RedisError:
        logger.warning("redis_healthcheck_failed", exc_info=True)
        return False
