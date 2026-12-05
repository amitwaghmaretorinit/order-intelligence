"""Pinned digest of the held-out manifest.

`oi fixtures lock` alone cannot make edited held-out cases pass: the new manifest
digest must also be written here, which shows up as a reviewed code change.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from oi.eval.manifest import MANIFEST

HELDOUT_MANIFEST_SHA256 = "b743017b13577cc2fc6e07f3808c49990831e4468dad7cbc2f460e5526a24892"


def manifest_digest(directory: Path) -> str:
    return hashlib.sha256((directory / MANIFEST).read_bytes()).hexdigest()


def check_pin(directory: Path, expected: str = HELDOUT_MANIFEST_SHA256) -> None:
    actual = manifest_digest(directory)
    if actual != expected:
        raise ValueError(
            f"{directory / MANIFEST} ({actual[:12]}) does not match the pinned digest "
            f"({expected[:12]}) in oi/eval/pins.py"
        )
