"""Regression tests for cache invalidation and fixed-window rate limiting."""

from __future__ import annotations

import asyncio
import fnmatch

from app.core import cache
from app.core.config import settings


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, ex: int) -> None:
        del ex
        self.values[key] = value

    async def scan(
        self,
        *,
        cursor: int,
        match: str,
        count: int,
    ) -> tuple[int, list[str]]:
        del cursor, count
        return 0, [key for key in self.values if fnmatch.fnmatch(key, match)]

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self.values.pop(key, None)

    async def incr(self, key: str) -> int:
        next_value = int(self.values.get(key, "0")) + 1
        self.values[key] = str(next_value)
        return next_value

    async def expire(self, key: str, seconds: int) -> None:
        del key, seconds


def test_cache_invalidation_and_rate_limit(monkeypatch) -> None:
    async def scenario() -> None:
        fake_redis = FakeRedis()
        monkeypatch.setattr(cache, "_redis", fake_redis)
        monkeypatch.setattr(settings, "cache_enabled", True)
        monkeypatch.setattr(settings, "rate_limit_enabled", True)
        monkeypatch.setattr(settings, "rate_limit_requests", 2)
        monkeypatch.setattr(settings, "rate_limit_window_seconds", 60)
        monkeypatch.setattr(cache.time, "time", lambda: 120.0)

        await cache.set_cached_json("monitoring-latest", {"station_id": 3}, {"id": 1})
        assert await cache.get_cached_json("monitoring-latest", {"station_id": 3}) == {
            "id": 1
        }
        await cache.invalidate_cache_namespace("monitoring-latest")
        assert (
            await cache.get_cached_json("monitoring-latest", {"station_id": 3}) is None
        )

        first = await cache.consume_rate_limit("127.0.0.1")
        second = await cache.consume_rate_limit("127.0.0.1")
        third = await cache.consume_rate_limit("127.0.0.1")
        assert first is not None and first.allowed and first.remaining == 1
        assert second is not None and second.allowed and second.remaining == 0
        assert third is not None and not third.allowed and third.remaining == 0

    asyncio.run(scenario())
