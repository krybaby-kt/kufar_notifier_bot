from typing import final

from pydantic import Field
from pydantic_settings import BaseSettings


@final
class BotSettings(BaseSettings):
    """Telegram bot configuration.

    Query limits and parse intervals are now per-tier (rows in the
    ``tiers`` table); only "global" knobs live here.

    Admin privileges are stored in the DB (``users.status='admin'``).
    Promote by hand:
    ``UPDATE users SET status = 'admin' WHERE id = <telegram_user_id>;``
    """

    bot_token: str = Field("", alias="BOT_TOKEN")
    support_contact: str = Field("@krybaby", alias="SUPPORT_CONTACT")
    parser_interval_seconds: int = Field(15, alias="PARSER_INTERVAL_SECONDS")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
