"""Runtime settings from environment variables or .env files.

Reads the repository-root `.env` (shared with docker compose), then `backend/.env`;
later files and real environment variables win.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

from oi.paths import REPO_ROOT


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", REPO_ROOT / "backend" / ".env"), extra="ignore"
    )

    database_url: str = "postgresql+psycopg://oi:oi@localhost:5432/oi"
    redis_url: str = "redis://localhost:6379/0"


def get_settings() -> Settings:
    return Settings()
