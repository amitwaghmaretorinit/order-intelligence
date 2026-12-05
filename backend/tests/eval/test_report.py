from oi.eval.report import render
from oi.eval.runner import CaseResult, RunSummary


def test_report_shows_metrics_and_failures() -> None:
    results = [
        CaseResult(case_id="ok-1", passed=True, checks={"value": True}, latency_ms=2.0),
        CaseResult(
            case_id="bad-1",
            passed=False,
            checks={"value": False},
            latency_ms=4.0,
            error="ValueError: x",
        ),
    ]
    summary = RunSummary.from_results(0, "heldout", results)
    md = render(
        summary,
        gate="all cases pass",
        gate_passed=False,
        provenance={"fixtures": "/repo/fixtures/x", "manifest": "abc123", "commit": "deadbee"},
    )
    assert "# Phase 00 evaluation (heldout)" in md
    assert "| Pass rate | 50.0% (1/2) |" in md
    assert "| p50 latency | 2.0 ms |" in md
    assert "| p95 latency | 4.0 ms |" in md
    assert "| Tokens in / out | 0 / 0 |" in md
    assert "| Cost | $0.0000 |" in md
    assert "**Gate: FAIL** (all cases pass)" in md
    assert "| bad-1 | value | ValueError: x |" in md
    assert "| Fixtures | /repo/fixtures/x |" in md
    assert "| Manifest SHA-256 | abc123 |" in md
    assert "| Commit | deadbee |" in md
