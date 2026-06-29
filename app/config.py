from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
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

    # OpenAI key for the agent's LLM brain. The .env names it `KEY`; we also
    # accept the conventional OPENAI_API_KEY. When empty/unset, the agent falls
    # back to the deterministic rule-based brain (so the system still runs).
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("KEY", "OPENAI_API_KEY"),
    )
    openai_model: str = "gpt-4o-mini"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
