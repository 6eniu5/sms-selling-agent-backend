from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment / .env.

    Keep all environment-specific values here so nothing is hard-coded
    deeper in the app. This is the single source of truth for config.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Starter API"
    environment: str = "development"

    database_url: str = "postgresql+psycopg2://app:app@db:5432/app"
    redis_url: str = "redis://redis:6379/0"

    # Browser origins allowed by CORS. Accepts a comma-separated string in env.
    cors_origins: list[str] = ["http://localhost:5173"]

    # Dev convenience: create tables from models on startup.
    # Set to false in production and use Alembic migrations instead.
    auto_create_tables: bool = True

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
