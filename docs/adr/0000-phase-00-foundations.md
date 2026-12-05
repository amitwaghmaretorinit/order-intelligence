# ADR 0000: Phase 0 foundations

- Status: accepted
- Date: 2026-12-05

## Context

Every later phase is judged against gates on held-out cases. Without reproducible data, deterministic oracles and a frozen suite, gate results would not be comparable across phases or machines.

## Decision

1. **Python backend** (FastAPI, Pydantic, SQLAlchemy 2 + Alembic, uv), departing from the roadmap's TypeScript edition. The Next.js UI arrives in Phase 1.
2. **Self-generated data** from `random.Random(seed)` with a fixed reference date (`AS_OF = 2026-11-30`), no Faker. Edge cases are planted deliberately. Small scale for development, full roadmap scale behind `--scale full`.
3. **Oracles first.** Pure functions for UOM, contract pricing (lowest applicable contract, never above list), VAT 5 % half-up, stock, credit and tenant permissions. Order history is priced by them, and they grade every phase.
4. **Hash-locked held-out suite.** `oi eval` and CI verify each case file against `fixtures/heldout/MANIFEST.sha256`, and the manifest's own digest is pinned in `oi/eval/pins.py`, so changing held-out cases needs both a re-lock and a reviewed code change. A Claude Code hook and deny rule block Claude from editing or re-locking them.
5. **Mock ERP as a separate HTTP service** with seeded fault injection, so failure handling can be tested from Phase 4 onward.

## Alternatives rejected

- *Faker for names*: output changes across library versions, which breaks the pinned dataset hash.
- *Grading with the model itself (LLM-as-judge) for money*: not deterministic; reserved for subjective checks such as relevance in Phase 1.
- *In-process ERP stubs only*: would not exercise timeouts, retries and HTTP errors the real system will face.
- *Scaffolding the Next.js app now*: no UI is needed until Phase 1.

## Consequences

- Changing the generator changes the dataset hash: the dev hash case and the pinned hash in `tests/data/test_generator.py` are updated in review. The held-out suite no longer pins a dataset hash (moved out on 2026-12-05 so generator fixes never force a held-out change).
- Contract prices above list are ignored by design.
- No model price table yet; cost fields stay 0 until Phase 1 records real token usage.

## Limitations

- The hook's shell-command check is a heuristic: it blocks the lock command and writes that name the held-out path, but an unusual command could slip past. An edit that is not re-locked fails the manifest check; an edit that is re-locked fails the pinned-digest test until `oi/eval/pins.py` is changed in review. Nothing stops a person who changes all three on purpose.
- `erp-mock` serves products and inventory only; pricing and ordering endpoints arrive with the phases that need them.
- Dataset determinism is pinned for one Python version line (3.12); a CPython change to `random` would surface as a failing hash case.
