# Phase 0 — Foundations: implementation plan

Spec: `docs/build-plan.html` (Phase 0 section) and `CLAUDE.md`. Roadmap: `docs/roadmap.pdf`.

Goal: the world the agent will live in (schema, seeded data, mock ERP) and the ruler
that measures it (oracles, eval harness, locked held-out fixtures). No LLM calls.

## Global constraints

- Backend is Python 3.12+, uv project in `backend/`, package `oi` under `backend/src/oi`.
- Ruff (lint + format), mypy strict, pytest. Every command runs from `backend/` via `uv run`.
- Money is `Decimal`, currency AED, VAT 5 %, rounding ROUND_HALF_UP to 0.01.
- Prices (list and contract) are per **base unit**; UOM factors convert to base units.
- Data generation uses only `random.Random(seed)` — no Faker — so output is identical everywhere.
- DB tests use the `db` fixture: skipped when Postgres is unreachable, **failed** when
  `OI_REQUIRE_DB=1` (set in CI).
- `web/` is not scaffolded in Phase 0 (no UI needed until Phase 1).

## Gate

On a clean machine: `docker compose up -d`, `uv run oi seed`, `uv run oi eval --phase 00`
succeed; the same seed yields an identical dataset hash; `uv run oi fixtures verify` passes.

---

### Task 1: Backend scaffold and CLI

Files: `backend/pyproject.toml`, `backend/.python-version`, `backend/src/oi/__init__.py`,
`backend/src/oi/cli.py`, `backend/src/oi/api/app.py`, `backend/tests/test_cli.py`,
`backend/tests/test_api.py`, root `.gitignore`.

1. Create uv project with deps: fastapi, uvicorn, pydantic, pydantic-settings, sqlalchemy,
   alembic, psycopg[binary], httpx; dev: pytest, ruff, mypy. Script `oi = "oi.cli:main"`.
2. RED: `test_cli.py` — `main(["--version"])` prints the package version and returns 0;
   unknown command returns non-zero. `test_api.py` — `GET /health` → 200 `{"status": "ok"}`.
   Expected: tests fail (module missing).
3. GREEN: argparse CLI with subcommand registry; FastAPI app with `/health`.
4. Expected: `uv run pytest` passes; `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src` clean.
5. Commit.

Test command: `uv run pytest -q`

### Task 2: Pricing, tax, UOM, stock, credit and permission oracles

Files: `backend/src/oi/domain/oracles.py`, `backend/tests/domain/test_oracles.py`.

Interfaces (produced, consumed by Tasks 4–6):
- `to_base_qty(qty: int, uom: str, factors: Mapping[str, int]) -> int` — raises `UnknownUom`; qty must be > 0 (`ValueError`).
- `PriceContract(sku, unit_price, valid_from, valid_to, min_qty_base)`.
- `unit_price(list_price, contracts, on: date, qty_base) -> Decimal` — lowest applicable contract price, else list price.
- `money(x) -> Decimal` quantize 0.01 HALF_UP; `line_total(unit_price, qty_base)`; `vat(amount, rate=Decimal("0.05"))`.
- `available(on_hand, reserved) -> int` (never negative); `shortfall(qty_base, stock: Mapping[str,int], warehouse: str | None) -> int`.
- `credit_ok(balance, limit, order_total) -> bool` (balance + total ≤ limit).
- `Actor(role: Literal["customer_user","sales_rep","admin"], customer_ids: frozenset[str])`; `can_act_for(actor, customer_id) -> bool`.

1. RED: one test per behaviour above incl. edge cases (expired contract ignored, min-qty not met, half-up rounding 0.005→0.01, reserved > on_hand, unknown UOM, cross-tenant customer_user denied, admin allowed).
2. GREEN: pure functions, no I/O.
3. Commit.

Test command: `uv run pytest -q`

### Task 3: Domain schema (SQLAlchemy + Alembic)

Files: `backend/src/oi/db/models.py`, `backend/src/oi/db/session.py`, `backend/src/oi/config.py`,
`backend/src/oi/migrations/` (env.py, script.py.mako, versions/0001_initial.py),
`backend/tests/conftest.py`, `backend/tests/db/test_schema.py`, `docker-compose.yml`, `.env.example`.

Tables: categories, suppliers, products, uom_conversions, warehouses, inventory, customers,
delivery_addresses, price_contracts, substitutes, orders, order_lines, approvals,
idempotency_keys, audit_log. The migration also runs `CREATE EXTENSION IF NOT EXISTS vector`.

1. docker-compose: `db` (pgvector/pgvector:pg17, user/password/db `oi`, port 5432, healthcheck),
   `redis` (redis:7-alpine, 6379).
2. RED: `test_schema.py` (unit) — metadata contains exactly the 15 tables; (db) — after
   `upgrade_db()` the tables exist and the `vector` extension is installed; idempotency key unique.
3. GREEN: models, `config.Settings` (DATABASE_URL default `postgresql+psycopg://oi:oi@localhost:5432/oi`),
   `upgrade_db(url)` using a programmatic Alembic `Config` with `script_location = oi:migrations`.
4. Commit.

Test command: `uv run pytest -q`

### Task 4: Seeded synthetic data generator and loader

Files: `backend/src/oi/data/generator.py`, `backend/src/oi/data/loader.py`,
`backend/tests/data/test_generator.py`, `backend/tests/db/test_loader.py`; CLI `oi seed`.

Interfaces: `generate(seed: int, scale: Scale) -> Dataset` (Dataset: one list of plain row
dicts per table, keyed by table name); `dataset_hash(ds) -> str` (sha256 of canonical JSON);
`load(ds, engine)` truncates and inserts.
Scales: small = 500 products / 20 categories / 50 customers / 2 warehouses / 10 suppliers /
1,000 orders; full = 5,000 / 20 / 500 / 5 / 50 / 25,000 (≈100k lines), 24 months of history.

1. RED: same seed → same hash; different seed → different hash; counts match scale;
   planted edge cases present: ≥10 ambiguous product names, ≥10 near-duplicate SKU pairs,
   every product has a BOX or CTN conversion and some have both, ≥5 % discontinued each with
   ≥1 compatible substitute, ≥5 incompatible substitute pairs, ≥5 % of inventory rows short
   (available 0), contracts for ≥30 % of customers, ≥5 customers within 10 % of credit limit,
   order lines priced with the oracles. (db) `load` then row counts equal dataset counts.
2. GREEN: generator with fixed vocabularies; loader; `oi seed [--seed 42] [--scale small|full]`
   runs `upgrade_db` then `load`, prints the dataset hash.
3. Commit.

Test command: `uv run pytest -q`

### Task 5: Mock ERP service with fault injection

Files: `backend/src/oi/erp_mock/app.py`, `backend/tests/erp_mock/test_faults.py`,
`backend/Dockerfile`, compose service `erp-mock` (port 8081).

Endpoints: `GET /health`, `GET /inventory/{sku}`, `GET /products/{sku}`,
`GET/PUT /_faults` with `{latency_ms, error_rate, timeout_rate, hang_ms, seed}`.
Data access goes through a `Repository` protocol injected as a FastAPI dependency.

1. RED: default no faults → 200; error_rate 1 → 503 with JSON error body; latency adds ≥ latency_ms;
   timeout_rate 1 → response delayed ≥ hang_ms then 504; same fault seed → same fault sequence;
   `/_faults` and `/health` never faulted; unknown SKU → 404.
2. GREEN: middleware + in-memory repository for tests, SQL repository for runtime.
3. Commit.

Test command: `uv run pytest -q`

### Task 6: Evaluation harness, fixtures and lock

Files: `backend/src/oi/eval/` (`cases.py`, `manifest.py`, `runner.py`, `report.py`,
`suites/phase00.py`), `fixtures/dev/phase-00.jsonl`, `fixtures/heldout/phase-00.jsonl`,
`fixtures/heldout/MANIFEST.sha256`, tests under `backend/tests/eval/`; CLI `oi eval`, `oi fixtures lock|verify`.

Interfaces: `Case(id, phase, kind, input, expected, tags)`; `CaseResult(case_id, passed,
checks: dict[str,bool], latency_ms, tokens_in, tokens_out, cost_usd, trace: list)`;
`run(phase, suite) -> RunSummary(pass_rate, p50_ms, p95_ms, tokens, cost, results)`;
report written to `docs/evals/phase-NN.md`, traces to `eval-runs/` (git-ignored).

1. RED: manifest lock/verify round-trip; verify fails on edited file and on unlisted file;
   runner refuses heldout when manifest fails; p50/p95 computed correctly; report contains
   pass rate, latency, tokens and cost; phase-00 suite grades oracle cases (price, VAT, UOM,
   stock, credit, permission) against hand-computed expectations.
2. GREEN: implement; write ≥20 dev and ≥20 held-out phase-00 cases; lock manifest.
3. Commit.

Test command: `uv run pytest -q`

### Task 7: CI, Claude Code guard rails, release docs

Files: `.github/workflows/ci.yml`, `.claude/settings.json`, `.claude/hooks/block-heldout.py`,
`backend/CLAUDE.md`, `README.md`, `docs/adr/0000-phase-00-foundations.md`,
`docs/architecture.md`, `docs/evals/phase-00.md`, `backend/tests/test_hook.py`.

1. RED: hook script exits 2 for Edit/Write on a `fixtures/heldout/` path, 0 otherwise.
2. GREEN: hook + settings; CI job with Postgres service: ruff, format check, mypy, pytest
   (`OI_REQUIRE_DB=1`), `oi seed`, `oi fixtures verify`, `oi eval --phase 00`.
3. Run the gate locally; write README, ADR, architecture diagram, eval report.
4. Commit.

Test command: `uv run pytest -q`
