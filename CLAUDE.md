# Order Intelligence

Practice project: an AI order-taking system for a B2B wholesale distributor, built in 12 progressive phases — from a basic chatbot to a production-grade autonomous commercial agent. Full roadmap: `docs/roadmap.pdf`.

## Problem

Orders arrive by chat, email, phone and sales reps. Staff manually resolve products, check stock and customer-specific pricing, find substitutes, validate credit and delivery, get approval and create ERP sales orders. Goal: automate this safely.

## Core principles

- Start with the simplest architecture that works. Add autonomy only when a measured limitation justifies it.
- The LLM investigates and proposes; **pricing, authorisation, approval and order execution stay deterministic code**.
- Never invent SKUs, prices or stock — every fact comes from a tool/data source.
- Synthetic data and a simulated ERP only. No real transactions.
- Orders must be idempotent — no duplicate or unauthorised orders, ever.

## Stack

Python backend, TypeScript frontend. (Deviation from the roadmap's TypeScript edition — decided 2026-12-05.)

Backend (`backend/`, Python 3.12+):
- uv (packages and virtualenvs), Ruff (lint/format), mypy strict
- FastAPI (API), Pydantic v2 (validation, structured output schemas)
- SQLAlchemy 2 + Alembic (ORM, migrations), pgvector
- Anthropic Python SDK (raw tool loop first; Claude Agent SDK later)
- MCP Python SDK
- pytest, OpenTelemetry

Frontend (`web/`):
- Next.js + TypeScript, pnpm
- API types generated from FastAPI's OpenAPI schema — never hand-written
- Playwright (end-to-end)

Shared infra:
- PostgreSQL + pgvector, Redis (cache/sessions)
- Docker Compose for local infra and mock ERP services
- Sandbox (Phase 10): isolated container, no network, no ERP credentials

## Phases

1. Basic chatbot
2. Prompt engineering + structured output
3. Retrieval-augmented (RAG) product matching
4. Tool-enabled chatbot
5. Deterministic order workflow
6. Context-aware conversation + memory
7. Single autonomous agent
8. Advanced tool design + MCP
9. Multi-agent orchestration
10. Adaptive reasoning + sandboxing
11. Guardrails, verification and recovery
12. Production-grade autonomous system

## Working agreement per phase

Learn → design → implement → deliberately break → evaluate against a frozen baseline → document trade-offs → tag a release (`phase-NN`).
Do not advance until the phase's success gate (see roadmap) passes.

Each release includes: README, architecture diagram, runnable Docker setup, test fixtures, evaluation report, limitations, and a short ADR.

## Evaluation rules

- Keep dev fixtures and held-out eval fixtures separate; freeze the held-out suite before tuning.
- Use deterministic oracles for prices, UOM, permissions and constraints.
- Record pass rates, tokens, cost, p50/p95 latency and tool traces.

## Current status

Phase 0 (foundations) complete on branch `phase-00-foundations`: self-generated seeded data, mock ERP, oracles, locked eval suite. Next: Phase 1 (basic chatbot; scaffold `web/`).

Run backend commands from `backend/` with `uv run` (see `backend/CLAUDE.md`). Held-out fixtures are frozen: never edit `fixtures/heldout/`.
