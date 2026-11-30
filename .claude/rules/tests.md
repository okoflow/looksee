---
paths:
  - "apps/api/tests/**"
  - "apps/inference/tests/**"
  - "packages/shared/tests/**"
  - "ee/api/tests/**"
---

# Tests

- One test module per source module, next to its package. Name each test after the behaviour it proves.
- Unit tests need no PostgreSQL, Valkey, MediaMTX, or network: use the in-memory adapters and small fakes for ports. Create model fixtures in a temporary directory.
- Integration tests read `TEST_DATABASE_URL` and `TEST_REDIS_URL` and are skipped without them. Each PostgreSQL test creates and drops its own schema; Valkey tests use unique keys.
- Warnings are errors (`filterwarnings = ["error"]` in `pyproject.toml`); fix the cause instead of filtering it.
- Run `uv run pytest -q` for the touched package before you finish.
