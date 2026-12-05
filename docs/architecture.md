# Architecture (Phase 0)

Phase 0 builds the environment the agent will work in and the instruments that measure it. Nothing calls an LLM yet.

```mermaid
flowchart LR
  subgraph compose[Docker Compose]
    db[(Postgres 17 + pgvector)]
    redis[(Redis 7)]
    erp[erp-mock :8081<br/>FastAPI + fault injection]
  end
  gen[oi.data.generator<br/>seeded, fixed AS_OF] -->|oi seed| db
  erp -->|SqlRepository| db
  oracles[oi.domain.oracles<br/>UOM, price, VAT, stock,<br/>credit, permissions]
  gen --> oracles
  subgraph eval[oi.eval]
    runner[runner<br/>pass rate, p50/p95,<br/>tokens, cost, traces]
    manifest[manifest<br/>SHA-256 lock]
  end
  fixtures[fixtures/dev<br/>fixtures/heldout] --> runner
  manifest -. verifies .-> fixtures
  runner -->|grades with| oracles
  runner --> report[docs/evals/phase-NN.md]
  api[oi.api<br/>/health] -.-> db
```

## Boundaries that later phases must keep

- **Deterministic core.** `oi.domain.oracles` decides price, tax, UOM, stock, credit and tenant access. The model will propose; this code decides. The same functions grade evaluations.
- **ERP behind HTTP.** The agent reaches business data only through services such as `erp-mock`, which can inject latency, 503s and hang-then-504 timeouts. A seed fixes the fault for each (method, path, n-th call) so scenarios replay under concurrent traffic to different endpoints; concurrent calls to the same endpoint, or several workers, are not ordered.
- **Frozen measurement.** Held-out cases are hash-locked; `oi eval` refuses to run them if the manifest does not verify, and a Claude Code hook blocks edits to them.
