# Contributing

Thank you for helping build Looksee. This guide covers how to set up a development environment, the checks a change has to pass, and how commits and pull requests are shaped. Everyone participating agrees to the [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to contribute

- **Report a bug** with the bug report issue form. Include the commit or release, the deployment shape, and the logs of the affected service.
- **Propose a feature** with the feature request form. Describe the problem before the solution; small, well-scoped proposals land faster.
- **Report a vulnerability** privately as described in [SECURITY.md](SECURITY.md).
- **Improve documentation** in the [looksee-docs](https://github.com/okoflow/looksee-docs) repository; the README files in this repository describe the code, not the product.
- **Send a pull request** for an open issue. Comment on the issue first for anything larger than a fix, so the approach is agreed before the work.

## Repository layout

| Path                     | What lives there                                                   |
| ------------------------ | ------------------------------------------------------------------ |
| `apps/api`               | FastAPI control plane: workflows, cameras, events, actions, alerts |
| `apps/inference`         | ONNX detection service: decoding, models, tracking                 |
| `apps/studio`            | Next.js interface: workflow editor and live monitor                |
| `packages/shared`        | Pydantic wire contracts between the API and inference              |
| `ee/api`                 | Enterprise node types and integrations under `ee/LICENSE`          |
| `models`                 | Local model bundles with `manifest.json` and `model.onnx`          |
| `docker`, `compose.yaml` | MediaMTX configuration and the deployment stack                    |

Each Python package and Studio has a README that explains its internal layout and the rules for extending it.

## Development setup

Prerequisites: [uv](https://docs.astral.sh/uv/), Python 3.12, Node.js 26, [Bun](https://bun.sh/) 1.4, Docker with Compose 2.24 or later.

```bash
git clone https://github.com/okoflow/looksee.git
cd looksee
cp .env.example .env

uv sync --all-packages --extra cpu
(cd apps/studio && bun install --frozen-lockfile)
```

Run the infrastructure in containers and the services natively. Set private `POSTGRES_PASSWORD`, `MTX_MEDIA_PASSWORD`, and `STORAGE_PASSWORD` values in `.env`. Set `DATABASE_URL` to the local PostgreSQL address and `S3_ENDPOINT_URL=http://localhost:9000`, `S3_ACCESS_KEY_ID=looksee`, and `S3_SECRET_ACCESS_KEY` to the storage password.

The example sets `REDIS_URL=redis://localhost:6379/0` and `MEDIAMTX_RTSP_URL=rtsp://localhost:8554` for the native inference service. If you change the published ports, update these URLs too. `compose.native.yaml` points MediaMTX at the host API and shares the host playback cache. Bind the development API to an address reachable from the container on your trusted development network.

```bash
mkdir -p data/media-cache
docker compose -f compose.yaml -f compose.native.yaml up -d --build postgres redis mediamtx storage-init

uv run --package looksee-api alembic -c apps/api/alembic.ini upgrade head
uv run --package looksee-api fastapi dev --host 0.0.0.0 apps/api/src/api/main.py
uv run --package looksee-inference faststream run inference.main:app
(cd apps/studio && bun run dev)
```

Studio serves `http://localhost:3000`, the API `http://localhost:8000` with OpenAPI at `/docs`. `docker compose up -d --build` runs the whole stack from images instead.

Compose installs the default bundle into an empty `models/`. To install it natively, run `uv run --package looksee-api python -m api.entrypoints.models_init`. For a custom bundle, place its directory and files in `models/` as described in the [model guide](https://github.com/okoflow/looksee-docs/blob/main/en/models.md).

## Checks

`scripts/checks.sh` runs the same checks as CI on each pull request. Use `--fast` during development and run the full suite before you push.

```bash
scripts/checks.sh                  # everything CI runs
scripts/checks.sh --fast           # without migrations and the Studio build
scripts/checks.sh python studio    # only these groups: python, studio, compose
```

The Compose group validates the deployment stack and the native development override. For a full Python run, configure the [migration database](.claude/rules/migrations.md) and the [integration test services](.claude/rules/tests.md). Apply formatting fixes with `uv run ruff format .` or, from `apps/studio`, `bun run lint:fix`.

Install the git hooks once with `uv run lefthook install`. Before a commit they format and lint the staged files, and before a push they run `scripts/checks.sh --fast`.

## Code guidelines

Link the published configuration schema with `$schema` in JSON, a YAML language server modeline in YAML, or `#:schema` in TOML. Keep fields in the order the schema lists them. In TOML, list a table's values before its subtables. If a tool only publishes a reference configuration, follow its field order.

### Python

For the Python packages and repository scripts, follow the [Python rules](.claude/rules/python.md). For changes to the ORM or Alembic revisions, use the [migration rules](.claude/rules/migrations.md).

### Studio

Follow the [Studio rules](.claude/rules/studio.md) for components, slice boundaries, and frontend checks.

### Tests

Use the [test rules](.claude/rules/tests.md) for fixtures, isolation, and package-level test commands.

### Agents

Edit the corresponding file in [.claude/rules](.claude/rules) when an area rule changes. Its `paths` select the files where the rule applies. The [edit hook](.claude/hooks/post-edit.sh) runs the applicable Ruff, Biome, and Studio ast-grep checks after an edit.

The [instruction checker](scripts/lint_harness.py) runs as part of `scripts/checks.sh`. It verifies references in `AGENTS.md`, `CLAUDE.md`, and the repository's `.claude/` configuration, skipping nested agent worktrees.

## Commits

Commits follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/): `type(scope): description`.

- Types: `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`. Only `feat` and `fix` move the version.
- The scope is an area such as `api`, `inference`, `studio`, `shared`, `ee`, never a file name.
- The description is imperative and lowercase, under 72 characters, without a trailing period. It says what the change does, not what task it closes.
- A breaking change carries `!` before the colon and a `BREAKING CHANGE:` footer that states what an operator must do.
- One commit is one logical change that builds and passes on its own. Add a body only for what the diff cannot show: the problem, the reason for the approach, a constraint. Footers such as `Fixes #12` go last.
- Commits credit people. Do not add generator or tooling trailers.

## Pull requests

- One pull request is one standalone change. Split anything above roughly 400 changed lines unless the parts only make sense together; stack dependent branches on each other rather than on `main`.
- The title is the merge commit subject and follows the commit format. The body says what changed and why in a few sentences and names the risky spot. Add `Verified:` with the checks you ran and `Fixes #N` when it closes an issue.
- Attach a screenshot or recording for visible Studio changes.
- CI has to pass. Reviews focus on correctness, layering, and whether the change is the smallest one that solves the problem.

## Licensing of contributions

Code outside `ee/` is licensed under Apache-2.0 and code inside `ee/` under the [Looksee Enterprise license](ee/LICENSE). By submitting a contribution you agree that it is licensed under the license of the directory it lands in.
