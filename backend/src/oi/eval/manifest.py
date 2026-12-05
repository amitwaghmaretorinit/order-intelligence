"""SHA-256 manifest that freezes the held-out suite before any tuning."""

from __future__ import annotations

import hashlib
from pathlib import Path

MANIFEST = "MANIFEST.sha256"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _files(directory: Path) -> list[Path]:
    return sorted(p for p in directory.glob("*.jsonl") if p.is_file())


def lock(directory: Path) -> Path:
    """Record the hash of every case file. Run only when deliberately changing the suite."""
    lines = [f"{_digest(p)}  {p.name}\n" for p in _files(directory)]
    target = directory / MANIFEST
    target.write_text("".join(lines))
    return target


def verify(directory: Path) -> list[str]:
    """Problems found; an empty list means the suite matches its manifest."""
    manifest = directory / MANIFEST
    if not manifest.exists():
        return [f"no {MANIFEST}"]
    recorded: dict[str, str] = {}
    for line in manifest.read_text().splitlines():
        digest, _, name = line.partition("  ")
        recorded[name] = digest
    problems = []
    present = {p.name: p for p in _files(directory)}
    for name, digest in recorded.items():
        if name not in present:
            problems.append(f"missing: {name}")
        elif _digest(present[name]) != digest:
            problems.append(f"changed: {name}")
    problems += [f"not in manifest: {name}" for name in present if name not in recorded]
    return problems
