"""Replace the database contents with a generated dataset."""

from __future__ import annotations

from sqlalchemy import Engine, insert, text

from oi.data.generator import TABLE_ORDER, Dataset
from oi.db.models import Base

CHUNK = 5_000
SERIAL_TABLES = ("categories", "suppliers", "delivery_addresses", "price_contracts")


def load(ds: Dataset, engine: Engine) -> None:
    """Truncate every domain table and insert `ds` in one transaction."""
    tables = ", ".join(f'"{name}"' for name in Base.metadata.tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        for name in TABLE_ORDER:
            rows = ds.tables[name]
            for start in range(0, len(rows), CHUNK):
                conn.execute(insert(Base.metadata.tables[name]), rows[start : start + CHUNK])
        for name in SERIAL_TABLES:
            conn.execute(
                text(
                    f"SELECT setval(pg_get_serial_sequence('{name}', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM {name}), 0) + 1, false)"
                )
            )
