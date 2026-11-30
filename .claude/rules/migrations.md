---
paths:
  - "apps/api/alembic/**"
  - "apps/api/src/api/adapters/persistence/models/**"
---

# Migrations

- Never edit a migration that is already on `main`. Add a forward migration for every ORM change. The delivery outbox starts the incremental history after `0001`.
- Test the migration on a fresh database and on one at the previous head, then confirm `uv run --package looksee-api alembic -c apps/api/alembic.ini check` reports no new operations.
- Primary keys default to `uuidv7()`, which needs PostgreSQL 18 or later.
- `scripts/checks.sh python` applies the migrations and runs `alembic check` when `DATABASE_URL` points at PostgreSQL.
