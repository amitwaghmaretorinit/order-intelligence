from pathlib import Path

from oi.eval.manifest import MANIFEST, lock, verify


def make_suite(tmp_path: Path) -> Path:
    d = tmp_path / "heldout"
    d.mkdir()
    (d / "phase-00.jsonl").write_text('{"id": "a"}\n')
    (d / "phase-01.jsonl").write_text('{"id": "b"}\n')
    return d


def test_lock_then_verify_passes(tmp_path: Path) -> None:
    d = make_suite(tmp_path)
    lock(d)
    assert (d / MANIFEST).exists()
    assert verify(d) == []


def test_edited_file_fails_verification(tmp_path: Path) -> None:
    d = make_suite(tmp_path)
    lock(d)
    (d / "phase-00.jsonl").write_text('{"id": "tuned"}\n')
    assert verify(d) == ["changed: phase-00.jsonl"]


def test_unlisted_file_fails_verification(tmp_path: Path) -> None:
    d = make_suite(tmp_path)
    lock(d)
    (d / "phase-02.jsonl").write_text("{}\n")
    assert verify(d) == ["not in manifest: phase-02.jsonl"]


def test_deleted_file_fails_verification(tmp_path: Path) -> None:
    d = make_suite(tmp_path)
    lock(d)
    (d / "phase-01.jsonl").unlink()
    assert verify(d) == ["missing: phase-01.jsonl"]


def test_missing_manifest_fails_verification(tmp_path: Path) -> None:
    assert verify(make_suite(tmp_path)) == [f"no {MANIFEST}"]
