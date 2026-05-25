from typing import final

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings


@final
class DatabaseSettings(BaseSettings):
    """Database configuration.

    Reads the full SQLAlchemy URL from DATABASE_URL so the same code works
    across PostgreSQL, MySQL, and SQLite. Engine-specific fields are kept
    as optional fallbacks for code that references them directly.
    """

    database_url: str = Field("", alias="DATABASE_URL")

    postgres_user: str = Field("", alias="POSTGRES_USER")
    postgres_password: str = Field("", alias="POSTGRES_PASSWORD")
    postgres_server: str = Field("", alias="POSTGRES_SERVER")
    postgres_port: int = Field(5432, alias="POSTGRES_PORT")
    postgres_db: str = Field("", alias="POSTGRES_DB")

    @computed_field
    def sqlalchemy_database_uri(self) -> str:
        return self.database_url

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
