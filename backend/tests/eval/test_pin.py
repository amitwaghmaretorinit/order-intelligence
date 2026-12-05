from pathlib import Path

import pytest

from oi.eval.manifest import MANIFEST, lock
from oi.eval.pins import HELDOUT_MANIFEST_SHA256, check_pin, manifest_digest
from oi.paths import FIXTURES


def test_repository_manifest_matches_pinned_digest() -> None:
    """Changing held-out cases needs a re-lock AND a reviewed change to oi/eval/pins.py."""
    assert manifest_digest(FIXTURES / "heldout") == HELDOUT_MANIFEST_SHA256


def test_check_pin_rejects_relocked_suite(tmp_path: Path) -> None:
    (tmp_path / "phase-00.jsonl").write_text("{}\n")
    lock(tmp_path)
    with pytest.raises(ValueError, match="does not match the pinned digest"):
        check_pin(tmp_path, expected="0" * 64)


def test_check_pin_accepts_matching_digest(tmp_path: Path) -> None:
    (tmp_path / "phase-00.jsonl").write_text("{}\n")
    lock(tmp_path)
    check_pin(tmp_path, expected=manifest_digest(tmp_path))
    assert (tmp_path / MANIFEST).exists()
