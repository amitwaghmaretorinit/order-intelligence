from pathlib import Path

import pytest

from oi.eval.cases import Case
from oi.eval.manifest import lock
from oi.eval.runner import CaseResult, ManifestError, percentile, run, run_cases


def case(cid: str) -> Case:
    return Case(id=cid, phase=0, kind="k", input={}, expected={})


def test_percentile_uses_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]
    assert percentile(values, 50) == 50.0
    assert percentile(values, 95) == 95.0
    assert percentile([7.0], 95) == 7.0
    assert percentile([], 50) == 0.0


def test_run_cases_summarises_results() -> None:
    def grade(c: Case) -> CaseResult:
        return CaseResult(
            case_id=c.id,
            passed=c.id != "bad",
            checks={"ok": c.id != "bad"},
            tokens_in=10,
            tokens_out=5,
            cost_usd=0.001,
        )

    summary = run_cases(0, "dev", [case("a"), case("b"), case("bad")], grade)
    assert summary.total == 3
    assert summary.passed == 2
    assert summary.pass_rate == pytest.approx(2 / 3)
    assert summary.tokens_in == 30
    assert summary.tokens_out == 15
    assert summary.cost_usd == pytest.approx(0.003)
    assert [r.latency_ms >= 0 for r in summary.results] == [True] * 3


def test_grader_exception_fails_the_case() -> None:
    def grade(c: Case) -> CaseResult:
        raise RuntimeError("boom")

    summary = run_cases(0, "dev", [case("a")], grade)
    assert summary.passed == 0
    assert summary.results[0].error == "RuntimeError: boom"


def test_heldout_run_refuses_unverified_fixtures(tmp_path: Path) -> None:
    heldout = tmp_path / "heldout"
    heldout.mkdir()
    (heldout / "phase-00.jsonl").write_text("")
    with pytest.raises(ManifestError):
        run(0, "heldout", tmp_path)
    lock(heldout)
    (heldout / "phase-00.jsonl").write_text("\n")
    with pytest.raises(ManifestError, match=r"changed: phase-00\.jsonl"):
        run(0, "heldout", tmp_path)


def test_unknown_phase_rejected(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="no evaluation suite for phase 99"):
        run(99, "dev", tmp_path)
