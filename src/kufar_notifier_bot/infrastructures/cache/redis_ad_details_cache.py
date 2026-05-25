from dataclasses import dataclass
import json
from typing import final

from redis.asyncio import Redis
from redis.exceptions import RedisError
import structlog

from kufar_notifier_bot.application.interfaces.ad_details_cache import (
    AdDetailsCacheProtocol,
)
from kufar_notifier_bot.application.interfaces.kufar_api import KufarItemDetails

logger = structlog.get_logger(__name__)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class RedisAdDetailsCache(AdDetailsCacheProtocol):
    """Redis-backed ad details cache. Fails open on any Redis error.

    Keys are namespaced ``kufar:ad:<ad_id>``. Values are JSON of
    ``{"description": str|null, "phone": str|null}``. TTL is applied on
    every ``SET``; Redis handles expiry server-side, no client-side
    sweep needed.

    Failure mode is «pretend the cache isn't there»: any ``RedisError``
    becomes a debug-level log, callers see a miss for ``get`` and a
    no-op for ``set``. The bot keeps working with fresh fetches.
    """

    redis: Redis
    ttl_seconds: int = 3600
    key_prefix: str = "kufar:ad:"

    def _key(self, ad_id: int) -> str:
        return f"{self.key_prefix}{ad_id}"

    async def get(self, ad_id: int) -> KufarItemDetails | None:
        try:
            raw = await self.redis.get(self._key(ad_id))
        except RedisError:
            logger.debug("redis get failed — cache miss", ad_id=ad_id)
            return None
        if raw is None:
            return None
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            logger.debug("redis payload decode failed", ad_id=ad_id)
            return None
        return KufarItemDetails(
            description=data.get("description"),
            phone_hidden=bool(data.get("phone_hidden", True)),
        )

    async def set(self, ad_id: int, value: KufarItemDetails) -> None:
        if value.description is None:
            return
        payload = json.dumps(
            {"description": value.description, "phone_hidden": value.phone_hidden},
            ensure_ascii=False,
        )
        try:
            await self.redis.set(self._key(ad_id), payload, ex=self.ttl_seconds)
        except RedisError:
            logger.debug("redis set failed — skipping cache write", ad_id=ad_id)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class NullAdDetailsCache(AdDetailsCacheProtocol):
    """No-op cache used when REDIS_URL is empty (local dev without infra)."""

    async def get(self, ad_id: int) -> KufarItemDetails | None:
        return None

    async def set(self, ad_id: int, value: KufarItemDetails) -> None:
        return
