"""Runtime settings from environment variables (or a .env file)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://oi:oi@localhost:5432/oi"
    redis_url: str = "redis://localhost:6379/0"


def get_settings() -> Settings:
    return Settings()
