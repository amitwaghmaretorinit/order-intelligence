from pathlib import Path

import pytest

from oi.eval.cases import CaseFileError, load_cases


def write(path: Path, *lines: str) -> Path:
    path.write_text("\n".join(lines) + "\n")
    return path


def test_loads_cases_from_jsonl(tmp_path: Path) -> None:
    f = write(
        tmp_path / "c.jsonl",
        '{"id": "a", "phase": 0, "kind": "vat", "input": {}, "expected": {}}',
        "",
        '{"id": "b", "phase": 0, "kind": "vat", "input": {}, "expected": {}, "tags": ["x"]}',
    )
    cases = load_cases(f)
    assert [c.id for c in cases] == ["a", "b"]
    assert cases[1].tags == ["x"]


def test_duplicate_ids_rejected(tmp_path: Path) -> None:
    line = '{"id": "a", "phase": 0, "kind": "vat", "input": {}, "expected": {}}'
    with pytest.raises(CaseFileError, match="duplicate id 'a'"):
        load_cases(write(tmp_path / "c.jsonl", line, line))


def test_invalid_line_reports_line_number(tmp_path: Path) -> None:
    f = write(
        tmp_path / "c.jsonl",
        '{"id": "a", "phase": 0, "kind": "vat", "input": {}, "expected": {}}',
        '{"id": "b"}',
    )
    with pytest.raises(CaseFileError, match=r"c.jsonl:2"):
        load_cases(f)
