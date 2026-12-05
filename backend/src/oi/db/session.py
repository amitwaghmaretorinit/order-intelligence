"""Engine creation and schema migration."""

from __future__ import annotations

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine

from oi.config import get_settings


def make_engine(url: str | None = None) -> Engine:
    return create_engine(url or get_settings().database_url)


def alembic_config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "oi:migrations")
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def upgrade_db(url: str | None = None) -> None:
    """Apply all migrations to the database at `url` (default: settings)."""
    command.upgrade(alembic_config(url or get_settings().database_url), "head")
