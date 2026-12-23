#!/bin/bash
# Stop and SubagentStop hook: checks the whole project and runs all the tests
# when Claude tries to finish, unless they already passed on the same code. This
# also covers files changed by shell commands, which the hook on edits does not
# see.
# Exit code 2 refuses the stop and sends the output back to Claude.

input=$(cat)
event=$(jq -r '.hook_event_name // empty' <<<"$input")
agent=$(jq -r '.agent_type // empty' <<<"$input")
cwd=$(jq -r '.cwd // empty' <<<"$input")
root=$(git -C "${cwd:-.}" rev-parse --show-toplevel 2>/dev/null) || root=$CLAUDE_PROJECT_DIR

if [ "$event" = "SubagentStop" ]; then
  # The reviewer reports failures, it does not fix them.
  [ "$agent" = "reviewer" ] && exit 0
  # Sub-agents that write code have their own worktree. The others only read,
  # and must not be held back by work in progress in the main checkout.
  git_dir=$(git -C "$root" rev-parse --absolute-git-dir)
  common_dir=$(cd "$root" && cd "$(git rev-parse --git-common-dir)" && pwd -P)
  [ "$git_dir" = "$common_dir" ] && exit 0
fi

# Identifies the current state of the code: last commit, changes and new files.
code_state() {
  cd "$root" || return
  {
    git rev-parse HEAD
    git diff HEAD --binary
    git ls-files --others --exclude-standard -z | xargs -0 shasum
  } </dev/null 2>/dev/null | shasum
}
state=$(code_state)

# Nothing to check if the code is the same as when every check last passed. Each
# worktree has its own git directory, so its own record.
passed=$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)/ideator-checks-passed
[ "$(cat "$passed" 2>/dev/null)" = "$state" ] && exit 0

failed=0
output=""
run() {
  local result code
  result=$("$@" 2>&1)
  code=$?
  # pytest exits with 5 when there are no tests yet.
  if [ "$code" -eq 5 ] && [[ "$*" == *pytest* ]]; then code=0; fi
  if [ "$code" -ne 0 ]; then
    failed=1
    output+="\$ $*"$'\n'"$(tail -n 60 <<<"$result")"$'\n\n'
  fi
}

if [ -f "$root/backend/pyproject.toml" ] && cd "$root/backend"; then
  run uv run --quiet ruff format --check
  run uv run --quiet ruff check
  run uv run --quiet pyright --warnings
  run uv run --quiet pytest -q
fi

if [ -f "$root/frontend/package.json" ] && cd "$root/frontend"; then
  run pnpm exec prettier --check .
  run pnpm exec oxlint --deny-warnings
  run pnpm exec tsc -b
  run pnpm exec vitest run --passWithNoTests
fi

session=$(jq -r '[.session_id, .agent_id] | map(select(. != null)) | join("-")' <<<"$input")
refusal="${TMPDIR:-/tmp}/ideator-refused-stop-${session:-unknown}"

if [ "$failed" -eq 0 ]; then
  rm -f "$refusal"
  # The state from before the checks: a file changed meanwhile was not checked.
  echo "$state" 2>/dev/null >"$passed"
  exit 0
fi

# Claude was already refused and has changed nothing since: it chose to report
# the failure instead of fixing it. Let it finish, and warn the user.
active=$(jq -r '.stop_hook_active // false' <<<"$input")
if [ "$active" = "true" ] && [ "$(cat "$refusal" 2>/dev/null)" = "$state" ]; then
  rm -f "$refusal"
  jq -n --arg root "$root" '{systemMessage: "Claude finished while checks still fail in \($root)."}'
  exit 0
fi

echo "$state" >"$refusal"
cat >&2 <<EOF
Checks fail in $root.

- If your own changes caused this, or the user asked you to fix it, the work is not done: fix it.
- Otherwise, change nothing. Tell the user plainly what fails, answer what they asked, and finish: you will not be refused again.

$output
EOF
exit 2
