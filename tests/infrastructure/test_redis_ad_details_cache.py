"""Tests for the Redis-backed ad-details cache.

Uses a hand-rolled ``FakeRedis`` instead of a real Redis connection or
the ``fakeredis`` package — keeps the dep tree small and the tests
synchronous-friendly. We only need the three operations the cache
calls: ``get``, ``set`` (with optional ``ex`` TTL), and the ability to
raise ``RedisError`` on demand to verify the fail-open behaviour.
"""

import pytest
from redis.exceptions import RedisError

from kufar_notifier_bot.application.interfaces.kufar_api import KufarItemDetails
from kufar_notifier_bot.infrastructures.cache.redis_ad_details_cache import (
    NullAdDetailsCache,
    RedisAdDetailsCache,
)


class _FakeRedis:
    """Minimal async stand-in for ``redis.asyncio.Redis``.

    Implements only the surface the cache touches: ``get`` and ``set``.
    Set ``raise_on_get`` / ``raise_on_set`` to simulate Redis outages
    and verify the cache fails open (logs warn, returns None / no-op).
    """

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.last_ex: int | None = None
        self.raise_on_get = False
        self.raise_on_set = False

    async def get(self, key: str) -> str | None:
        if self.raise_on_get:
            raise RedisError("simulated outage")
        return self.store.get(key)

    async def set(
        self,
        key: str,
        value: str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool:
        if self.raise_on_set:
            raise RedisError("simulated outage")
        if nx and key in self.store:
            return False
        self.store[key] = value
        self.last_ex = ex
        return True


@pytest.fixture
def fake_redis() -> _FakeRedis:
    return _FakeRedis()


@pytest.fixture
def cache(fake_redis: _FakeRedis) -> RedisAdDetailsCache:
    return RedisAdDetailsCache(redis=fake_redis, ttl_seconds=3600)  # type: ignore[arg-type]


class TestSetGetRoundtrip:
    async def test_set_then_get_returns_same_value(
        self,
        cache: RedisAdDetailsCache,
    ) -> None:
        value = KufarItemDetails(description="iPhone 15", phone_hidden=False)
        await cache.set(123, value)

        got = await cache.get(123)
        assert got is not None
        assert got.description == "iPhone 15"
        assert got.phone_hidden is False

    async def test_set_applies_configured_ttl(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        await cache.set(123, KufarItemDetails(description="x", phone_hidden=True))
        assert fake_redis.last_ex == 3600

    async def test_get_miss_returns_none(
        self,
        cache: RedisAdDetailsCache,
    ) -> None:
        assert await cache.get(999) is None

    async def test_key_namespaced_under_kufar_ad_prefix(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        await cache.set(42, KufarItemDetails(description="x", phone_hidden=True))
        assert "kufar:ad:42" in fake_redis.store


class TestPhoneHiddenRoundtrip:
    async def test_phone_hidden_false_preserved(
        self,
        cache: RedisAdDetailsCache,
    ) -> None:
        await cache.set(1, KufarItemDetails(description="d", phone_hidden=False))
        got = await cache.get(1)
        assert got is not None
        assert got.phone_hidden is False

    async def test_phone_hidden_defaults_to_true_on_legacy_payload(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        fake_redis.store["kufar:ad:5"] = '{"description": "legacy"}'
        got = await cache.get(5)
        assert got is not None
        assert got.phone_hidden is True


class TestEmptyDescriptionSkipsCache:
    async def test_none_description_not_written(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        await cache.set(
            1,
            KufarItemDetails(description=None, phone_hidden=False),
        )
        assert "kufar:ad:1" not in fake_redis.store


class TestFailOpen:
    async def test_redis_error_on_get_returns_none(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        fake_redis.raise_on_get = True
        assert await cache.get(1) is None

    async def test_redis_error_on_set_is_swallowed(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        fake_redis.raise_on_set = True
        await cache.set(1, KufarItemDetails(description="d", phone_hidden=False))


class TestMalformedPayload:
    async def test_invalid_json_treated_as_miss(
        self,
        cache: RedisAdDetailsCache,
        fake_redis: _FakeRedis,
    ) -> None:
        fake_redis.store["kufar:ad:7"] = "this is not json"
        assert await cache.get(7) is None


class TestNullAdDetailsCache:
    """Sanity check the no-op fallback used when REDIS_URL is empty."""

    async def test_get_always_returns_none(self) -> None:
        cache = NullAdDetailsCache()
        assert await cache.get(1) is None

    async def test_set_is_silent_noop(self) -> None:
        cache = NullAdDetailsCache()
        await cache.set(1, KufarItemDetails(description="x", phone_hidden=False))
