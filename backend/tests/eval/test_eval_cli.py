import json
from pathlib import Path

import pytest

from oi.cli import main
from oi.eval.manifest import MANIFEST

VAT = {
    "id": "",
    "phase": 0,
    "kind": "vat",
    "input": {"amount": "100.00"},
    "expected": {"value": "5.00"},
}


def fixtures(tmp_path: Path, n: int, wrong: int = 0) -> Path:
    root = tmp_path / "fixtures"
    for suite in ("dev", "heldout"):
        (root / suite).mkdir(parents=True)
        lines = [
            json.dumps(
                {
                    **VAT,
                    "id": f"{suite}-{i}",
                    "expected": {"value": "9.99" if i < wrong else "5.00"},
                }
            )
            for i in range(n)
        ]
        (root / suite / "phase-00.jsonl").write_text("\n".join(lines) + "\n")
    return root


def test_eval_heldout_passes_gate_and_writes_report(tmp_path: Path) -> None:
    root = fixtures(tmp_path, 20)
    assert main(["fixtures", "lock", "--dir", str(root / "heldout")]) == 0
    report = tmp_path / "report.md"
    code = main(
        [
            "eval",
            "--phase",
            "00",
            "--fixtures",
            str(root),
            "--report",
            str(report),
            "--traces",
            str(tmp_path / "runs"),
        ]
    )
    assert code == 0
    assert "**Gate: PASS**" in report.read_text()
    assert len(list((tmp_path / "runs").glob("*.jsonl"))) == 1


def test_eval_fails_gate_on_wrong_case(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = fixtures(tmp_path, 20, wrong=1)
    code = main(
        [
            "eval",
            "--phase",
            "0",
            "--suite",
            "dev",
            "--fixtures",
            str(root),
            "--traces",
            str(tmp_path / "runs"),
        ]
    )
    assert code == 1
    assert "95.0%" in capsys.readouterr().out


def test_eval_refuses_tampered_heldout(tmp_path: Path) -> None:
    root = fixtures(tmp_path, 20)
    main(["fixtures", "lock", "--dir", str(root / "heldout")])
    (root / "heldout" / "phase-00.jsonl").write_text("")
    code = main(
        ["eval", "--phase", "00", "--fixtures", str(root), "--traces", str(tmp_path / "runs")]
    )
    assert code == 2


def test_fixtures_verify_reports_problems(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = fixtures(tmp_path, 1)
    assert main(["fixtures", "verify", "--dir", str(root / "heldout")]) == 1
    assert f"no {MANIFEST}" in capsys.readouterr().out


def test_eval_with_custom_fixtures_refuses_default_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = fixtures(tmp_path, 20)
    main(["fixtures", "lock", "--dir", str(root / "heldout")])
    code = main(
        ["eval", "--phase", "0", "--fixtures", str(root), "--traces", str(tmp_path / "runs")]
    )
    assert code == 2
    assert "--report" in capsys.readouterr().out
