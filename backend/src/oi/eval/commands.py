"""`oi eval` and `oi fixtures` commands."""

from __future__ import annotations

import argparse
from pathlib import Path

from oi.paths import EVAL_REPORTS, EVAL_RUNS, FIXTURES


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ev = sub.add_parser("eval", help="run a phase's evaluation suite")
    ev.add_argument("--phase", type=int, required=True)
    ev.add_argument("--suite", choices=("heldout", "dev"), default="heldout")
    ev.add_argument("--fixtures", type=Path, default=FIXTURES)
    ev.add_argument("--report", type=Path, help="default: docs/evals/phase-NN.md for heldout")
    ev.add_argument("--traces", type=Path, default=EVAL_RUNS)
    ev.set_defaults(handler=_eval)

    fx = sub.add_parser("fixtures", help="lock or verify the held-out suite")
    fx.add_argument("action", choices=("lock", "verify"))
    fx.add_argument("--dir", type=Path, default=FIXTURES / "heldout")
    fx.set_defaults(handler=_fixtures)


def _eval(args: argparse.Namespace) -> int:
    from oi.eval.report import render, write_traces
    from oi.eval.runner import ManifestError, phase_suite, run

    spec = phase_suite(args.phase)
    official = args.fixtures.resolve() == FIXTURES.resolve()
    if args.suite == "heldout" and not official and args.report is None:
        print("Custom --fixtures: pass --report PATH; the default report is for repo fixtures.")
        return 2
    try:
        summary = run(args.phase, args.suite, args.fixtures)
    except ManifestError as exc:
        print(exc)
        return 2
    passed = spec.gate_passed(summary)
    md = render(summary, spec.gate, passed, _provenance(args.fixtures / args.suite))
    report = args.report or (
        EVAL_REPORTS / f"phase-{args.phase:02d}.md" if args.suite == "heldout" else None
    )
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(md)
    traces = write_traces(summary, args.traces)
    print(md)
    print(f"traces: {traces}" + (f"\nreport: {report}" if report else ""))
    return 0 if passed else 1


def _provenance(directory: Path) -> dict[str, str]:
    import subprocess

    from oi.eval.manifest import MANIFEST
    from oi.eval.pins import manifest_digest

    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    info = {"fixtures": str(directory.resolve()), "commit": commit or "unknown"}
    if (directory / MANIFEST).exists():
        info["manifest"] = manifest_digest(directory)
    return info


def _fixtures(args: argparse.Namespace) -> int:
    from oi.eval.manifest import lock, verify

    if args.action == "lock":
        print(f"locked {lock(args.dir)}")
        return 0
    problems = verify(args.dir)
    for p in problems:
        print(p)
    if not problems:
        print(f"{args.dir}: verified")
    return 1 if problems else 0
