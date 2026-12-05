from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Engine, insert, inspect, text
from sqlalchemy.exc import IntegrityError

from oi.db.models import Base

TABLES = {
    "categories",
    "suppliers",
    "products",
    "uom_conversions",
    "warehouses",
    "inventory",
    "customers",
    "delivery_addresses",
    "price_contracts",
    "substitutes",
    "orders",
    "order_lines",
    "approvals",
    "idempotency_keys",
    "audit_log",
}


def test_metadata_defines_domain_tables() -> None:
    assert set(Base.metadata.tables) == TABLES


def test_migration_creates_all_tables(db_engine: Engine) -> None:
    assert set(inspect(db_engine).get_table_names()) >= TABLES


def test_migration_matches_models(db_engine: Engine) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with db_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_vector_extension_installed(db_engine: Engine) -> None:
    with db_engine.connect() as conn:
        found = conn.scalar(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'"))
    assert found == 1


def test_order_idempotency_key_is_unique(db_engine: Engine) -> None:
    from oi.db.models import Customer, Order

    with db_engine.connect() as conn, conn.begin() as tx:
        conn.execute(
            insert(Customer),
            {
                "id": "CTEST",
                "name": "Test",
                "tier": "B",
                "credit_limit": Decimal("1000"),
                "balance": Decimal("0"),
                "payment_terms_days": 30,
            },
        )
        row = {
            "customer_id": "CTEST",
            "order_date": date(2026, 1, 1),
            "status": "committed",
            "subtotal": Decimal("0"),
            "vat": Decimal("0"),
            "total": Decimal("0"),
            "idempotency_key": "same-key",
        }
        conn.execute(insert(Order), {**row, "id": "SO-T1"})
        with pytest.raises(IntegrityError):
            conn.execute(insert(Order), {**row, "id": "SO-T2"})
        tx.rollback()
