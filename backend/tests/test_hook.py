import json
import os
import subprocess
import sys

import pytest

from oi.paths import REPO_ROOT

HOOK = REPO_ROOT / ".claude" / "hooks" / "block-heldout.py"


def run_hook(payload: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        cwd=REPO_ROOT,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(REPO_ROOT)},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_blocks_writes_to_heldout_fixtures(tool: str) -> None:
    path = str(REPO_ROOT / "fixtures" / "heldout" / "phase-00.jsonl")
    result = run_hook({"tool_name": tool, "tool_input": {"file_path": path}})
    assert result.returncode == 2
    assert "held-out" in result.stderr


def test_blocks_notebook_edit_on_heldout() -> None:
    result = run_hook(
        {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "fixtures/heldout/x.ipynb"}}
    )
    assert result.returncode == 2


def test_allows_dev_fixtures() -> None:
    path = str(REPO_ROOT / "fixtures" / "dev" / "phase-00.jsonl")
    assert run_hook({"tool_name": "Edit", "tool_input": {"file_path": path}}).returncode == 0


def test_allows_similarly_named_paths() -> None:
    result = run_hook({"tool_name": "Write", "tool_input": {"file_path": "docs/heldout-notes.md"}})
    assert result.returncode == 0


@pytest.mark.parametrize(
    "path",
    [
        "fixtures/x/../heldout/phase-00.jsonl",
        "Fixtures/HeldOut/phase-00.jsonl",
        str(REPO_ROOT / "fixtures" / "dev" / ".." / "heldout" / "MANIFEST.sha256"),
    ],
)
def test_blocks_disguised_heldout_paths(path: str) -> None:
    assert run_hook({"tool_name": "Edit", "tool_input": {"file_path": path}}).returncode == 2


@pytest.mark.parametrize("payload", ["not json", "[1, 2]", "null"])
def test_malformed_input_blocks(payload: str) -> None:
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 2


@pytest.mark.parametrize(
    "command",
    [
        "uv run oi fixtures lock",
        "echo '{}' > fixtures/heldout/phase-00.jsonl",
        "echo x >> ../fixtures/heldout/phase-01.jsonl",
        "sed -i '' 's/a/b/' fixtures/heldout/phase-00.jsonl",
        "cp /tmp/x.jsonl fixtures/heldout/",
        "rm fixtures/heldout/MANIFEST.sha256",
        "git checkout other -- fixtures/heldout",
    ],
)
def test_blocks_shell_writes_to_heldout(command: str) -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": command}})
    assert result.returncode == 2, command


@pytest.mark.parametrize(
    "command",
    [
        "uv run oi fixtures verify",
        "uv run oi eval --phase 0 --suite heldout 2>&1 | tail -5",
        "cat fixtures/heldout/phase-00.jsonl",
        "git diff fixtures/heldout",
        "rm src/oi/_probe.py && git commit -m 'guard heldout cases; block fixtures lock'",
    ],
)
def test_allows_read_only_shell_commands(command: str) -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": command}})
    assert result.returncode == 0, command
