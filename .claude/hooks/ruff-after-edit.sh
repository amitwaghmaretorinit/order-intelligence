#!/bin/sh
# PostToolUse hook: format and lint a backend Python file Claude just edited.
# Exit 2 feeds remaining lint errors back to Claude.
f=$(jq -r '.tool_input.file_path // empty')
case "$f" in
  */backend/*.py) ;;
  *) exit 0 ;;
esac
[ -f "$f" ] || exit 0
cd "$CLAUDE_PROJECT_DIR/backend" || exit 0
uv run --quiet ruff format --quiet "$f"
out=$(uv run --quiet ruff check --fix --quiet "$f" 2>&1) || { echo "$out" >&2; exit 2; }
exit 0
