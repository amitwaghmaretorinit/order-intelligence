from sqlalchemy import Engine, func, select, text

from oi.data.generator import SCALES, TABLE_ORDER, generate
from oi.data.loader import load
from oi.db.models import Base


def _counts(engine: Engine) -> dict[str, int]:
    with engine.connect() as conn:
        return {
            name: conn.scalar(select(func.count()).select_from(Base.metadata.tables[name])) or 0
            for name in TABLE_ORDER
        }


def test_load_inserts_every_row(db_engine: Engine) -> None:
    ds = generate(seed=42, scale=SCALES["small"])
    load(ds, db_engine)
    assert _counts(db_engine) == {name: len(ds.tables[name]) for name in TABLE_ORDER}


def test_reloading_replaces_data(db_engine: Engine) -> None:
    ds = generate(seed=42, scale=SCALES["small"])
    load(ds, db_engine)
    load(ds, db_engine)
    assert _counts(db_engine)["orders"] == len(ds.tables["orders"])


def test_sequences_continue_after_explicit_ids(db_engine: Engine) -> None:
    ds = generate(seed=42, scale=SCALES["small"])
    load(ds, db_engine)
    with db_engine.begin() as conn:
        new_id = conn.scalar(
            text("INSERT INTO categories (name) VALUES ('New category') RETURNING id")
        )
    assert new_id == len(ds.tables["categories"]) + 1
