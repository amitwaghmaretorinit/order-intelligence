#!/usr/bin/env python3
"""PreToolUse hook: refuse changes to fixtures/heldout/.

The held-out evaluation suite is frozen before tuning. Change it only deliberately,
by hand, then re-lock with `uv run oi fixtures lock`. Exit code 2 blocks the tool
call and shows stderr to Claude. Malformed input is blocked too (fail closed).

File tools: the path is resolved (.., symlinks) and compared case-insensitively,
because macOS file systems ignore case. Bash: blocks `fixtures lock` and commands
that write to a held-out path; read-only commands are allowed. Shell detection is a
heuristic; the manifest check in `oi eval`, CI and a pinned manifest digest back it up.
"""

import json
import os
import re
import sys

MESSAGE = (
    "Blocked: fixtures/heldout/ is the frozen held-out evaluation suite. "
    "Edit dev fixtures instead; changing held-out cases is a human decision "
    "followed by `uv run oi fixtures lock`."
)
WRITE_VERBS = re.compile(
    r"\b(tee|sed|mv|cp|rm|truncate|dd|ln|chmod|perl|python3?|"
    r"git\s+(checkout|restore|apply|mv|rm|stash))\b"
)
REDIRECT_TO_HELDOUT = re.compile(r">>?\s*\S*heldout")


def _norm(path: str) -> str:
    return os.path.normcase(os.path.realpath(path)).casefold()


def path_is_heldout(path: str) -> bool:
    project = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    target = _norm(os.path.join(project, path))
    heldout = _norm(os.path.join(project, "fixtures", "heldout"))
    if target == heldout or target.startswith(heldout + os.sep):
        return True
    parts = target.split(os.sep)
    return any(a == "fixtures" and b == "heldout" for a, b in zip(parts, parts[1:]))


def command_writes_heldout(command: str) -> bool:
    cmd = command.casefold()
    if re.search(r"\boi\s+fixtures\s+lock\b", cmd) or REDIRECT_TO_HELDOUT.search(cmd):
        return True
    # A write verb counts only when the command names the held-out path itself,
    # so commit messages or test names that mention "heldout" are not blocked.
    return "fixtures/heldout" in cmd and bool(WRITE_VERBS.search(cmd))


def blocked(payload: object) -> bool:
    if not isinstance(payload, dict):
        return True
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return True
    if payload.get("tool_name") == "Bash":
        return command_writes_heldout(str(tool_input.get("command", "")))
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    return isinstance(path, str) and path_is_heldout(path)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        payload = None
    if blocked(payload):
        print(MESSAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
