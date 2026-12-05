# Order Intelligence

An AI order-taking system for a B2B wholesale distributor, built in 12 gated phases, from a basic chatbot to a production-grade autonomous agent. Synthetic data and a simulated ERP only; no real transactions.

- Roadmap: [`docs/roadmap.pdf`](docs/roadmap.pdf)
- Build plan: [`docs/build-plan.html`](docs/build-plan.html)
- Project rules: [`CLAUDE.md`](CLAUDE.md)

**Status:** Phase 0 (foundations) complete: seeded data, mock ERP, deterministic oracles and a locked evaluation suite. No LLM calls yet.

## Quick start

Requires Docker, [uv](https://docs.astral.sh/uv/) and Python 3.12 (uv installs it if missing).

```sh
cp .env.example .env
docker compose up -d --build --wait   # Postgres + pgvector, Redis, erp-mock
cd backend
uv sync
uv run oi seed                        # migrate and load the small dataset (seed 42)
uv run oi fixtures verify             # held-out suite matches its manifest
uv run oi eval --phase 0              # Phase 0 gate on the held-out suite
uv run pytest -q
```

## Commands

| Command | What it does |
|---|---|
| `uv run oi seed [--seed N] [--scale small\|full]` | Apply migrations, replace all data with a generated dataset, print row counts and its hash |
| `uv run oi eval --phase N [--suite heldout\|dev]` | Grade a phase's cases; write `docs/evals/phase-NN.md` (held-out) and traces to `eval-runs/` |
| `uv run oi fixtures verify` / `lock` | Check or re-record the held-out manifest (`lock` only after a deliberate human change) |
| `curl localhost:8081/inventory/<sku>` | Mock ERP stock per warehouse; `PUT /_faults` injects latency, 503s or timeouts |

## Dataset

Generated from `random.Random(seed)` with a fixed reference date of 2026-11-30, so a seed gives the same data everywhere.

| | small (default) | full (roadmap) |
|---|---:|---:|
| Products / categories | 500 / 20 | 5,000 / 20 |
| Customers / warehouses | 50 / 2 | 500 / 5 |
| Suppliers | 10 | 50 |
| Orders / lines (24 months) | 1,000 / ~4,000 | 25,000 / ~100,000 |

Planted on purpose: identical names across SKUs, near-duplicate SKU families, BOX and CTN conversions, discontinued products with compatible substitutes, incompatible substitutes, stock shortages, current, expired and minimum-quantity contract prices, and customers near their credit limit.

## Layout

```
backend/            Python package `oi` (uv project)
  src/oi/domain/    deterministic oracles: UOM, price, VAT, stock, credit, permissions
  src/oi/db/        SQLAlchemy models; migrations in src/oi/migrations
  src/oi/data/      seeded generator and loader
  src/oi/erp_mock/  mock ERP with fault injection
  src/oi/eval/      evaluation runner, manifest, reports, per-phase suites
fixtures/dev/       cases to tune against
fixtures/heldout/   frozen, hash-locked cases (edits blocked by a Claude Code hook)
docs/               roadmap, build plan, architecture, ADRs, evaluation reports
```

## Phase 0 release evidence

- Architecture: [`docs/architecture.md`](docs/architecture.md)
- Decision record: [`docs/adr/0000-phase-00-foundations.md`](docs/adr/0000-phase-00-foundations.md)
- Evaluation: [`docs/evals/phase-00.md`](docs/evals/phase-00.md): 27/27 held-out cases pass. Deliberately setting VAT to 6 % fails 4 of 27 dev cases (VAT and the dataset-hash pin) and the gate.
- Limitations: listed in the ADR.
