# ADR 0000: Phase 0 foundations

- Status: accepted
- Date: 2026-12-05

## Context

Every later phase is judged against gates on held-out cases. Without reproducible data, deterministic oracles and a frozen suite, gate results would not be comparable across phases or machines.

## Decision

1. **Python backend** (FastAPI, Pydantic, SQLAlchemy 2 + Alembic, uv), departing from the roadmap's TypeScript edition. The Next.js UI arrives in Phase 1.
2. **Self-generated data** from `random.Random(seed)` with a fixed reference date (`AS_OF = 2026-11-30`), no Faker. Edge cases are planted deliberately. Small scale for development, full roadmap scale behind `--scale full`.
3. **Oracles first.** Pure functions for UOM, contract pricing (lowest applicable contract, never above list), VAT 5 % half-up, stock, credit and tenant permissions. Order history is priced by them, and they grade every phase.
4. **Hash-locked held-out suite** with a manifest checked by `oi eval`, CI and a PreToolUse hook.
5. **Mock ERP as a separate HTTP service** with seeded fault injection, so failure handling can be tested from Phase 4 onward.

## Alternatives rejected

- *Faker for names*: output changes across library versions, which breaks the pinned dataset hash.
- *Grading with the model itself (LLM-as-judge) for money*: not deterministic; reserved for subjective checks such as relevance in Phase 1.
- *In-process ERP stubs only*: would not exercise timeouts, retries and HTTP errors the real system will face.
- *Scaffolding the Next.js app now*: no UI is needed until Phase 1.

## Consequences

- Changing the generator changes the dataset hash; dev and held-out hash cases must be updated deliberately (held-out by a human, then re-locked).
- Contract prices above list are ignored by design.
- No model price table yet; cost fields stay 0 until Phase 1 records real token usage.

## Limitations

- The hook only guards Claude's file-edit tools; shell commands can still write to `fixtures/heldout/`. The manifest check in `oi eval` and CI catches that.
- `erp-mock` serves products and inventory only; pricing and ordering endpoints arrive with the phases that need them.
- Dataset determinism is pinned for one Python version line (3.12); a CPython change to `random` would surface as a failing hash case.
