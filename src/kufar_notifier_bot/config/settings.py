from pydantic import Field
from pydantic_settings import BaseSettings

from kufar_notifier_bot.config.app import AppSettings
from kufar_notifier_bot.config.bot import BotSettings
from kufar_notifier_bot.config.database import DatabaseSettings
from kufar_notifier_bot.config.redis import RedisSettings


class Settings(BaseSettings):
    """Main application settings that combines all configuration objects."""

    app: AppSettings = Field(default_factory=AppSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    bot: BotSettings = Field(default_factory=BotSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)

    @property
    def app_name(self) -> str:
        return self.app.app_name

    @property
    def environment(self) -> str:
        return self.app.environment

    @property
    def log_level(self) -> str:
        return self.app.log_level

    @property
    def debug(self) -> bool:
        return self.app.debug

    @property
    def database_url(self) -> str:
        return str(self.database.database_url)

    @property
    def sqlalchemy_database_uri(self) -> str:
        return str(self.database.sqlalchemy_database_uri)
