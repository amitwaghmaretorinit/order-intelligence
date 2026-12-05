"""Run a phase's cases through its grader and summarise quality, latency, tokens and cost."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from oi.eval.cases import Case, load_cases
from oi.eval.manifest import verify
from oi.eval.pins import check_pin
from oi.paths import FIXTURES


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    checks: dict[str, bool]
    latency_ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    trace: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


Grader = Callable[[Case], CaseResult]


def percentile(values: Sequence[float], p: float) -> float:
    """Nearest-rank percentile; 0.0 for no values."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(math.ceil(p / 100 * len(ordered)), 1)
    return ordered[rank - 1]


@dataclass
class RunSummary:
    phase: int
    suite: str
    results: list[CaseResult]
    total: int
    passed: int
    pass_rate: float
    p50_ms: float
    p95_ms: float
    tokens_in: int
    tokens_out: int
    cost_usd: float

    @classmethod
    def from_results(cls, phase: int, suite: str, results: list[CaseResult]) -> RunSummary:
        latencies = [r.latency_ms for r in results]
        passed = sum(r.passed for r in results)
        return cls(
            phase=phase,
            suite=suite,
            results=results,
            total=len(results),
            passed=passed,
            pass_rate=passed / len(results) if results else 0.0,
            p50_ms=percentile(latencies, 50),
            p95_ms=percentile(latencies, 95),
            tokens_in=sum(r.tokens_in for r in results),
            tokens_out=sum(r.tokens_out for r in results),
            cost_usd=sum(r.cost_usd for r in results),
        )


def run_cases(phase: int, suite: str, cases: Sequence[Case], grader: Grader) -> RunSummary:
    results = []
    for case in cases:
        start = time.perf_counter()
        try:
            result = grader(case)
        except Exception as exc:  # a crashing grader fails the case, never the run
            result = CaseResult(
                case_id=case.id, passed=False, checks={}, error=f"{type(exc).__name__}: {exc}"
            )
        result.latency_ms = (time.perf_counter() - start) * 1000
        results.append(result)
    return RunSummary.from_results(phase, suite, results)


@dataclass(frozen=True)
class PhaseSuite:
    grader: Grader
    gate: str
    gate_passed: Callable[[RunSummary], bool]


def _suites() -> dict[int, PhaseSuite]:
    from oi.eval.suites import phase00

    return {0: phase00.SUITE}


class ManifestError(RuntimeError):
    pass


def phase_suite(phase: int) -> PhaseSuite:
    suites = _suites()
    if phase not in suites:
        raise KeyError(f"no evaluation suite for phase {phase}")
    return suites[phase]


def run(phase: int, suite: str, fixtures_root: Path) -> RunSummary:
    spec = phase_suite(phase)
    directory = fixtures_root / suite
    if suite == "heldout":
        problems = verify(directory)
        if problems:
            raise ManifestError("held-out fixtures failed verification: " + "; ".join(problems))
        if directory.resolve() == (FIXTURES / suite).resolve():
            try:
                check_pin(directory)
            except ValueError as exc:
                raise ManifestError(str(exc)) from exc
    cases = load_cases(directory / f"phase-{phase:02d}.jsonl")
    return run_cases(phase, suite, cases, spec.grader)
