---
paths:
  - "apps/api/tests/**"
  - "apps/inference/tests/**"
  - "packages/shared/tests/**"
  - "ee/api/tests/**"
---

# Tests

- Keep one test module per source module in the package's `tests/` directory. Name each test after the behaviour it proves.
- Run unit tests with in-memory adapters and small fakes for ports, independently of PostgreSQL, Valkey, MediaMTX, and the network. Create model fixtures in a temporary directory because `models/` holds the operator's installed bundles.
- Integration tests read `TEST_DATABASE_URL` and `TEST_REDIS_URL`. A test skips when the URL for a service it needs is unset. Each PostgreSQL test creates and drops its own schema. Valkey tests use unique keys. CI supplies both services.
- Warnings are errors (`filterwarnings = ["error"]` in `pyproject.toml`); fix the cause instead of filtering it.
- Run `uv run pytest -q` with the touched package's test directory before you finish, for example `uv run pytest -q apps/api/tests`.
