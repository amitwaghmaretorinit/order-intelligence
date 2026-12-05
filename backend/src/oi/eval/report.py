"""Markdown evaluation report and JSONL trace output."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from oi.eval.runner import RunSummary


def render(
    summary: RunSummary,
    gate: str,
    gate_passed: bool,
    provenance: dict[str, str] | None = None,
) -> str:
    s = summary
    lines = [
        f"# Phase {s.phase:02d} evaluation ({s.suite})",
        "",
        f"**Gate: {'PASS' if gate_passed else 'FAIL'}** ({gate})",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Pass rate | {s.pass_rate:.1%} ({s.passed}/{s.total}) |",
        f"| p50 latency | {s.p50_ms:.1f} ms |",
        f"| p95 latency | {s.p95_ms:.1f} ms |",
        f"| Tokens in / out | {s.tokens_in:,} / {s.tokens_out:,} |",
        f"| Cost | ${s.cost_usd:.4f} |",
        "",
    ]
    if provenance:
        labels = {"fixtures": "Fixtures", "manifest": "Manifest SHA-256", "commit": "Commit"}
        lines += ["| Run | |", "|---|---|"]
        lines += [f"| {labels.get(k, k)} | {v} |" for k, v in provenance.items()]
        lines.append("")
    failures = [r for r in s.results if not r.passed]
    if failures:
        lines += ["## Failures", "", "| Case | Failed checks | Error |", "|---|---|---|"]
        for r in failures:
            failed = ", ".join(k for k, ok in r.checks.items() if not ok)
            lines.append(f"| {r.case_id} | {failed} | {r.error or ''} |")
        lines.append("")
    return "\n".join(lines)


def write_traces(summary: RunSummary, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = directory / f"{stamp}-phase-{summary.phase:02d}-{summary.suite}.jsonl"
    with path.open("w") as f:
        for r in summary.results:
            f.write(json.dumps(asdict(r), default=str) + "\n")
    return path
