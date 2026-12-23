#!/bin/bash
# PostToolUse hook: formats, lints and type-checks after an edit.
# Exit code 2 sends the output back to Claude.

file=$(jq -r '.tool_input.file_path // empty')
[ -f "$file" ] || exit 0

# Work from the file's own checkout, so that worktrees are checked too.
dir=$(dirname "$file")
root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || exit 0
path=$(git -C "$dir" rev-parse --show-prefix)$(basename "$file")
# The real path, without symlinks, so that ignore files match.
file="$root/$path"

failed=0
output=""
run() {
  local result
  if ! result=$("$@" 2>&1); then
    failed=1
    output+="\$ $*"$'\n'"$result"$'\n\n'
  fi
}

case "$path" in
  backend/*.py)
    cd "$root/backend" || exit 0
    run uv run --quiet ruff format "$file"
    # No --fix: it would delete an import added just before the code that uses it.
    run uv run --quiet ruff check "$file"
    run uv run --quiet pyright --warnings
    ;;
  frontend/*)
    cd "$root/frontend" || exit 0
    run pnpm exec prettier --write --ignore-unknown "$file"
    case "$path" in
      *.ts | *.tsx | *.mts | *.cts | *.js | *.jsx | *.mjs | *.cjs)
        run pnpm exec oxlint --deny-warnings "$file"
        run pnpm exec tsc -b
        ;;
    esac
    ;;
esac

if [ "$failed" -ne 0 ]; then
  printf 'Checks failed after editing %s:\n\n%s' "$path" "$output" >&2
  exit 2
fi
