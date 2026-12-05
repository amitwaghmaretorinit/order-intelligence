import json
import subprocess
import sys

import pytest

from oi.paths import REPO_ROOT

HOOK = REPO_ROOT / ".claude" / "hooks" / "block-heldout.py"


def run_hook(payload: dict[str, object]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload),
                          capture_output=True, text=True, check=False)


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_blocks_writes_to_heldout_fixtures(tool: str) -> None:
    path = str(REPO_ROOT / "fixtures" / "heldout" / "phase-00.jsonl")
    result = run_hook({"tool_name": tool, "tool_input": {"file_path": path}})
    assert result.returncode == 2
    assert "held-out" in result.stderr


def test_blocks_notebook_edit_on_heldout() -> None:
    result = run_hook({"tool_name": "NotebookEdit",
                       "tool_input": {"notebook_path": "fixtures/heldout/x.ipynb"}})
    assert result.returncode == 2


def test_allows_dev_fixtures() -> None:
    path = str(REPO_ROOT / "fixtures" / "dev" / "phase-00.jsonl")
    assert run_hook({"tool_name": "Edit", "tool_input": {"file_path": path}}).returncode == 0


def test_allows_similarly_named_paths() -> None:
    result = run_hook({"tool_name": "Write", "tool_input": {"file_path": "docs/heldout-notes.md"}})
    assert result.returncode == 0


def test_malformed_input_does_not_block() -> None:
    result = subprocess.run([sys.executable, str(HOOK)], input="not json",
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0
