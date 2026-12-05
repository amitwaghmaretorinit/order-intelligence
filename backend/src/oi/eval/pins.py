"""Pinned digest of the held-out manifest.

`oi fixtures lock` alone cannot make edited held-out cases pass: the new manifest
digest must also be written here, which shows up as a reviewed code change.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from oi.eval.manifest import MANIFEST

HELDOUT_MANIFEST_SHA256 = "87934d8fef76ac640d4bb35408b7dbdbc3d24c06b4fb6b078a4449c48d361818"


def manifest_digest(directory: Path) -> str:
    return hashlib.sha256((directory / MANIFEST).read_bytes()).hexdigest()


def check_pin(directory: Path, expected: str = HELDOUT_MANIFEST_SHA256) -> None:
    actual = manifest_digest(directory)
    if actual != expected:
        raise ValueError(
            f"{directory / MANIFEST} ({actual[:12]}) does not match the pinned digest "
            f"({expected[:12]}) in oi/eval/pins.py"
        )
