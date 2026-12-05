from fastapi.testclient import TestClient
from sqlalchemy import Engine

from oi.data.generator import SCALES, generate
from oi.data.loader import load
from oi.erp_mock.app import SqlRepository, create_app


def test_sql_repository_serves_seeded_inventory(db_engine: Engine) -> None:
    ds = generate(seed=42, scale=SCALES["small"])
    load(ds, db_engine)
    sku = ds.tables["products"][0]["sku"]
    client = TestClient(create_app(SqlRepository(db_engine)))

    r = client.get(f"/inventory/{sku}")

    assert r.status_code == 200
    expected = sorted(r["warehouse_code"] for r in ds.tables["inventory"] if r["sku"] == sku)
    assert [w["warehouse_code"] for w in r.json()["warehouses"]] == expected
    assert client.get(f"/products/{sku}").json()["name"] == ds.tables["products"][0]["name"]
