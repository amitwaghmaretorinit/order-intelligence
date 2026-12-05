import time
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from oi.erp_mock.app import InMemoryRepository, create_app

PRODUCTS = [
    {
        "sku": "GLV-0001-2",
        "name": "Nitrile Gloves M",
        "list_price": Decimal("0.1200"),
        "status": "active",
    }
]
INVENTORY = [
    {"sku": "GLV-0001-2", "warehouse_code": "DXB", "on_hand": 500, "reserved": 100},
    {"sku": "GLV-0001-2", "warehouse_code": "AUH", "on_hand": 10, "reserved": 10},
]


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(InMemoryRepository(PRODUCTS, INVENTORY)))


def set_faults(client: TestClient, **faults: float) -> None:
    assert client.put("/_faults", json=faults).status_code == 200


def test_product_lookup(client: TestClient) -> None:
    r = client.get("/products/GLV-0001-2")
    assert r.status_code == 200
    assert r.json()["list_price"] == "0.1200"


def test_inventory_reports_available_per_warehouse(client: TestClient) -> None:
    r = client.get("/inventory/GLV-0001-2")
    assert r.status_code == 200
    assert r.json() == {
        "sku": "GLV-0001-2",
        "warehouses": [
            {"warehouse_code": "DXB", "on_hand": 500, "reserved": 100, "available": 400},
            {"warehouse_code": "AUH", "on_hand": 10, "reserved": 10, "available": 0},
        ],
    }


@pytest.mark.parametrize("path", ["/products/NOPE", "/inventory/NOPE"])
def test_unknown_sku_is_404(client: TestClient, path: str) -> None:
    r = client.get(path)
    assert r.status_code == 404
    assert r.json() == {"error": "not_found", "sku": "NOPE"}


def test_no_faults_by_default(client: TestClient) -> None:
    assert client.get("/_faults").json() == {
        "latency_ms": 0,
        "error_rate": 0.0,
        "timeout_rate": 0.0,
        "hang_ms": 0,
        "seed": 0,
    }


def test_error_rate_one_returns_503(client: TestClient) -> None:
    set_faults(client, error_rate=1.0)
    r = client.get("/inventory/GLV-0001-2")
    assert r.status_code == 503
    assert r.json() == {"error": "service_unavailable", "injected": True}


def test_latency_delays_responses(client: TestClient) -> None:
    set_faults(client, latency_ms=60)
    start = time.perf_counter()
    assert client.get("/products/GLV-0001-2").status_code == 200
    assert time.perf_counter() - start >= 0.06


def test_timeout_hangs_then_returns_504(client: TestClient) -> None:
    set_faults(client, timeout_rate=1.0, hang_ms=60)
    start = time.perf_counter()
    r = client.get("/products/GLV-0001-2")
    assert r.status_code == 504
    assert time.perf_counter() - start >= 0.06


def test_same_seed_gives_same_fault_sequence(client: TestClient) -> None:
    def run() -> list[int]:
        set_faults(client, error_rate=0.5, seed=7)
        return [client.get("/products/GLV-0001-2").status_code for _ in range(30)]

    first = run()
    assert first == run()
    assert {200, 503} == set(first)


def test_health_and_fault_control_are_never_faulted(client: TestClient) -> None:
    set_faults(client, error_rate=1.0)
    assert client.get("/health").status_code == 200
    assert client.get("/_faults").status_code == 200


def test_invalid_fault_rate_rejected(client: TestClient) -> None:
    assert client.put("/_faults", json={"error_rate": 1.5}).status_code == 422


def test_fault_sequence_per_path_is_independent_of_other_requests() -> None:
    repo = InMemoryRepository(
        [*PRODUCTS, {**PRODUCTS[0], "sku": "TIS-0002-1"}],
        INVENTORY,
    )
    client = TestClient(create_app(repo))
    a, b = "/products/GLV-0001-2", "/products/TIS-0002-1"

    set_faults(client, error_rate=0.5, seed=11)
    alone = [client.get(a).status_code for _ in range(20)]

    set_faults(client, error_rate=0.5, seed=11)
    interleaved = []
    for _ in range(20):
        client.get(b)
        interleaved.append(client.get(a).status_code)

    assert interleaved == alone
