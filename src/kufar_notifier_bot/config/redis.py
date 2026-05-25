from typing import final

from pydantic import Field
from pydantic_settings import BaseSettings


@final
class RedisSettings(BaseSettings):
    """Redis connection + cache TTLs.

    The bot uses Redis for the shared per-ad ``/rendered`` + ``/phone``
    cache so multiple users with overlapping searches don't repeatedly
    hit Kufar for the same ad. If the URL is empty, the bot falls back
    to an in-process cache (used for local dev without docker-compose).
    """

    redis_url: str = Field("", alias="REDIS_URL")
    ad_cache_ttl_seconds: int = Field(3600, alias="KUFAR_AD_CACHE_TTL")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
