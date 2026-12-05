#!/usr/bin/env python3
"""PreToolUse hook: refuse file edits under fixtures/heldout/.

The held-out evaluation suite is frozen before tuning. Change it only deliberately,
by hand, then re-lock with `uv run oi fixtures lock`. Exit code 2 blocks the tool
call and shows stderr to Claude.
"""

import json
import sys
from pathlib import PurePath


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        tool_input = payload.get("tool_input") or {}
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    except (json.JSONDecodeError, AttributeError):
        return 0
    parts = PurePath(path).parts
    if any(a == "fixtures" and b == "heldout" for a, b in zip(parts, parts[1:])):
        print(
            "Blocked: fixtures/heldout/ is the frozen held-out evaluation suite. "
            "Edit dev fixtures instead; changing held-out cases is a human decision "
            "followed by `uv run oi fixtures lock`.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
