#!/usr/bin/env bash
# Every check a change has to pass. CI, the git hooks, and people run this one script.
#
#   scripts/checks.sh [--fast] [python] [studio] [compose]
#
# Without groups it runs all three. --fast skips the steps that need a database
# at head or take minutes: migrations and the Studio production build.
# Integration tests run only when TEST_DATABASE_URL and TEST_REDIS_URL are set.

set -euo pipefail

cd "$(dirname "$0")/.."

fast=false
groups=()
for argument in "$@"; do
  case "$argument" in
    --fast) fast=true ;;
    python | studio | compose) groups+=("$argument") ;;
    *)
      echo "unknown argument: $argument" >&2
      exit 2
      ;;
  esac
done
if [[ ${#groups[@]} -eq 0 ]]; then
  groups=(python studio compose)
fi

step() {
  local name="$1"
  shift

  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    echo "::group::$name"
  else
    printf '\n\033[1m==> %s\033[0m\n' "$name"
  fi

  local status=0
  "$@" || status=$?

  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    echo "::endgroup::"
  fi
  if [[ $status -ne 0 ]]; then
    echo "check failed: $name" >&2
    exit "$status"
  fi
}

alembic() {
  uv run --package looksee-api alembic -c apps/api/alembic.ini "$@"
}

studio() {
  (cd apps/studio && NEXT_TELEMETRY_DISABLED=1 bun run "$@")
}

compose_config() {
  # Compose refuses to resolve without the secrets; any value proves the file is valid.
  POSTGRES_PASSWORD=checks MTX_MEDIA_PASSWORD=checks STORAGE_PASSWORD=checks \
    docker compose --env-file .env.example -f compose.yaml "$@" config --quiet
}

python_checks() {
  step "Python lint" uv run ruff check .
  step "Python formatting" uv run ruff format --check .
  step "Python types" uv run pyright
  step "Python tests" uv run pytest -q
  step "Agent instructions" uv run python scripts/lint_harness.py

  if [[ $fast == false ]]; then
    step "Apply migrations" alembic upgrade head
    step "Migrations match the ORM" alembic check
  fi
}

studio_checks() {
  step "Studio lint" studio lint
  step "Studio architecture" studio lint:fsd
  step "Studio rules" studio lint:sg
  step "Studio unused code" studio lint:unused
  step "Studio types" studio typecheck

  if [[ $fast == false ]]; then
    step "Studio build" studio build
  fi
}

compose_checks() {
  step "Compose stack resolves" compose_config
  step "Native development stack resolves" compose_config -f compose.native.yaml
}

for group in "${groups[@]}"; do
  "${group}_checks"
done
