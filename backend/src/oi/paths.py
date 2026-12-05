"""Repository locations (backend/src/oi/paths.py -> repository root)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES = REPO_ROOT / "fixtures"
EVAL_REPORTS = REPO_ROOT / "docs" / "evals"
EVAL_RUNS = REPO_ROOT / "eval-runs"
