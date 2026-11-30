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
- Write short functions and name intermediate values. Use one blank line between independent guards, between preparation and the action it sets up, between an action and its return, and between cleanup steps for different resources.
- Keep the lines for one operation together. Cancel and await one task in the same block. Register related routers together and keep the fields of a result mapping together.
- Comment why, never what. No re-export boilerplate.
- Ruff formats Python at 120 columns and checks the rules in `pyproject.toml`. A `noqa` needs its reason on the same line. Pyright checks types; fix the type instead of adding `# pyright: ignore` unless the checker cannot see the value, and say why.
- `packages/shared` contracts reject unknown fields and keep no legacy aliases. When a payload changes, change the API and the inference service in the same change.
- Only `api.domain.workflow.extensions` and `api.application.entitlements` may import `ee`. `ee` may import the core.
- Run `scripts/checks.sh --fast python` before you finish.
