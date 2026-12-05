"""Shared fixtures. DB tests run against a throwaway `oi_test` database."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

TEST_DB_URL = os.environ.get(
    "OI_TEST_DATABASE_URL", "postgresql+psycopg://oi:oi@localhost:5432/oi_test"
)


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    """A freshly created, migrated test database.

    Skips when Postgres is unreachable, unless OI_REQUIRE_DB=1 (CI), where it fails.
    """
    url = make_url(TEST_DB_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError as exc:
        if os.environ.get("OI_REQUIRE_DB") == "1":
            raise
        pytest.skip(f"Postgres not reachable: {exc.orig}")
    finally:
        admin.dispose()

    from oi.db.session import upgrade_db

    upgrade_db(str(url.render_as_string(hide_password=False)))
    engine = create_engine(url)
    yield engine
    engine.dispose()
