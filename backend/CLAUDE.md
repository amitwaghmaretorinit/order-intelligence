# Backend rules

Python 3.12+, uv. Run everything from `backend/` with `uv run`.

- Before committing: `uv run ruff check . && uv run ruff format --check . && uv run mypy src tests && uv run pytest -q`.
- Tests first. DB tests take the `db_engine` fixture (throwaway `oi_test` database); never point tests at the dev `oi` database.
- `oi.domain` is pure: no I/O, no LLM calls, no imports from `oi.db`, `oi.api` or `oi.llm`. Money, tax, UOM, credit and permission decisions live only there.
- Money is `Decimal`; use `oracles.money()` for rounding (2 dp, half-up). Prices are per base unit.
- Data generation uses only `random.Random(seed)` and the fixed `AS_OF` date. Changing the generator changes the dataset hash pinned in fixtures; that is a deliberate, reviewed change.
- Schema changes: edit `oi/db/models.py`, then add an Alembic revision under `oi/migrations/versions/`; `test_migration_matches_models` must stay green.
- Never edit `../fixtures/heldout/` (a hook blocks it). Add or tune cases in `../fixtures/dev/`.
