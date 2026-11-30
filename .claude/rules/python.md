---
paths:
  - "apps/api/**/*.py"
  - "apps/inference/**/*.py"
  - "packages/shared/**/*.py"
  - "ee/api/**/*.py"
  - "scripts/**/*.py"
---

# Python

- Layers point inward: `entrypoints` call `application` use cases, which use `domain` models and ports the application owns. `domain` and the core `application` modules never import FastAPI, SQLAlchemy, Redis, httpx, adapters, or config; `apps/api/tests/test_architecture.py` fails if they do.
- Write short functions and name intermediate values. Use one blank line between independent guards, between preparation and the action it sets up, between an action and its return, and between cleanup steps for different resources. For example, leave a blank line between sending the HTTP response and returning from middleware.
- Keep the lines for one operation together. Cancel and await one task in the same block. Register related routers together and keep the fields of a result mapping together.
- Comment why, never what. No re-export boilerplate.
- Ruff formats Python at 120 columns. The rules in `pyproject.toml` cover PEP 8 (`E`), security (`S`), async (`ASYNC`), and timezones (`DTZ`). Each `noqa` needs its reason on the same line. Fix type errors reported by Pyright. Use `# pyright: ignore` only when the checker cannot see the value and explain why.
- `packages/shared` contracts reject unknown fields and keep no legacy aliases. When a payload changes, update the API and the inference service in the same pull request.
- Only `api.domain.workflow.extensions` and `api.application.entitlements` may import `ee`. `ee` may import the core.
- Run `scripts/checks.sh --fast python` before you finish.
