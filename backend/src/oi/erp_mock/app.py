"""Simulated ERP with switchable faults (latency, 5xx errors, hangs/timeouts).

Each request's fault is decided by (seed, method, path, n-th call to that path), so a
failure scenario replays even when other endpoints are called concurrently. `/health`
and `/_faults` are never faulted. Run with:
    uv run uvicorn oi.erp_mock.app:create_runtime_app --factory --port 8081
"""

from __future__ import annotations

import asyncio
import random
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, Protocol

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import Engine, select

from oi.domain.oracles import available

Row = dict[str, Any]
UNFAULTED = ("/health", "/_faults")


class Repository(Protocol):
    def product(self, sku: str) -> Row | None: ...
    def inventory(self, sku: str) -> list[Row]: ...


class InMemoryRepository:
    def __init__(self, products: Sequence[Row], inventory: Sequence[Row]) -> None:
        self._products = {p["sku"]: p for p in products}
        self._inventory = list(inventory)

    def product(self, sku: str) -> Row | None:
        return self._products.get(sku)

    def inventory(self, sku: str) -> list[Row]:
        return [r for r in self._inventory if r["sku"] == sku]


class SqlRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def product(self, sku: str) -> Row | None:
        from oi.db.models import Product

        with self._engine.connect() as conn:
            row = conn.execute(select(Product.__table__).where(Product.sku == sku)).first()
        return dict(row._mapping) if row else None

    def inventory(self, sku: str) -> list[Row]:
        from oi.db.models import Inventory

        with self._engine.connect() as conn:
            rows = conn.execute(
                select(Inventory.__table__)
                .where(Inventory.sku == sku)
                .order_by(Inventory.warehouse_code)
            )
            return [dict(r._mapping) for r in rows]


class Faults(BaseModel):
    latency_ms: int = Field(0, ge=0)
    error_rate: float = Field(0.0, ge=0.0, le=1.0)
    timeout_rate: float = Field(0.0, ge=0.0, le=1.0)
    hang_ms: int = Field(0, ge=0)
    seed: int = 0


def create_app(repo: Repository) -> FastAPI:
    app = FastAPI(title="Mock ERP")
    # Faults are decided per (seed, method, path, n-th request to that path), so one
    # endpoint's fault sequence does not depend on traffic to other endpoints. State is
    # per process: run a single worker when faults must replay.
    state: dict[str, Any] = {"faults": Faults(), "counts": Counter()}

    @app.middleware("http")
    async def inject_faults(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in UNFAULTED:
            return await call_next(request)
        faults: Faults = state["faults"]
        key = (request.method, request.url.path)
        counts: Counter[tuple[str, str]] = state["counts"]
        n = counts[key]
        counts[key] += 1
        rng = random.Random(f"{faults.seed}:{key[0]}:{key[1]}:{n}")
        if faults.latency_ms:
            await asyncio.sleep(faults.latency_ms / 1000)
        if rng.random() < faults.timeout_rate:
            await asyncio.sleep(faults.hang_ms / 1000)
            return JSONResponse({"error": "gateway_timeout", "injected": True}, status_code=504)
        if rng.random() < faults.error_rate:
            return JSONResponse({"error": "service_unavailable", "injected": True}, status_code=503)
        return await call_next(request)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/_faults")
    def get_faults() -> Faults:
        faults: Faults = state["faults"]
        return faults

    @app.put("/_faults")
    def put_faults(faults: Faults) -> Faults:
        state["faults"] = faults
        state["counts"] = Counter()
        return faults

    def not_found(sku: str) -> JSONResponse:
        return JSONResponse({"error": "not_found", "sku": sku}, status_code=404)

    @app.get("/products/{sku}", response_model=None)
    def product(sku: str) -> Row | JSONResponse:
        row = repo.product(sku)
        if row is None:
            return not_found(sku)
        return {**row, "list_price": str(row["list_price"])}

    @app.get("/inventory/{sku}", response_model=None)
    def inventory(sku: str) -> Row | JSONResponse:
        rows = repo.inventory(sku)
        if not rows:
            return not_found(sku)
        return {
            "sku": sku,
            "warehouses": [
                {
                    "warehouse_code": r["warehouse_code"],
                    "on_hand": r["on_hand"],
                    "reserved": r["reserved"],
                    "available": available(r["on_hand"], r["reserved"]),
                }
                for r in rows
            ],
        }

    return app


def create_runtime_app() -> FastAPI:
    from oi.db.session import make_engine

    return create_app(SqlRepository(make_engine()))
