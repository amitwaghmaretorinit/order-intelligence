"""Evaluation cases: one JSON object per line in fixtures/<suite>/phase-NN.jsonl."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError


class Case(BaseModel):
    id: str
    phase: int
    kind: str
    input: dict[str, Any]
    expected: dict[str, Any]
    tags: list[str] = []


class CaseFileError(ValueError):
    pass


def load_cases(path: Path) -> list[Case]:
    cases: list[Case] = []
    seen: set[str] = set()
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            case = Case.model_validate(json.loads(line))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise CaseFileError(f"{path.name}:{n}: {exc}") from exc
        if case.id in seen:
            raise CaseFileError(f"{path.name}:{n}: duplicate id {case.id!r}")
        seen.add(case.id)
        cases.append(case)
    return cases
