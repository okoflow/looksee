#!/usr/bin/env bash
# PostToolUse hook: lint the file an agent just edited and show it what is wrong.
# Exit 2 hands stderr back to the agent; exit 0 means nothing to report.

set -uo pipefail

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"
file="$(python3 -c 'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))')"

if [[ -z "$file" || ! -f "$file" ]]; then
  exit 0
fi

case "$file" in
  "$root"/*) relative="${file#"$root"/}" ;;
  *) exit 0 ;;
esac

report=""

collect() {
  local output

  if ! output="$("$@" 2>&1)"; then
    report+="$ ${*}"$'\n'"${output}"$'\n\n'
  fi
}

studio() {
  (cd apps/studio && bun run --silent "$@")
}

cd "$root" || exit 0

case "$relative" in
  *.py)
    collect uv run --quiet ruff check --quiet "$relative"
    collect uv run --quiet ruff format --check --quiet "$relative"
    ;;
  apps/studio/*.ts | apps/studio/*.tsx)
    studio_file="${relative#apps/studio/}"
    collect studio biome check "$studio_file"
    if [[ "$studio_file" == src/* && "$studio_file" != src/shared/ui/* ]]; then
      collect studio ast-grep scan "$studio_file"
    fi
    ;;
  apps/studio/*.js | apps/studio/*.mjs | apps/studio/*.json | apps/studio/*.jsonc | apps/studio/*.css)
    collect studio biome check "${relative#apps/studio/}"
    ;;
esac

if [[ -n "$report" ]]; then
  printf 'Checks failed for %s; fix them before you go on.\n\n%s' "$relative" "$report" >&2
  exit 2
fi
