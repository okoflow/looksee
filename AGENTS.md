# Looksee

Self-hosted video analytics system for live streams, browser webcams, and local video files. It runs ONNX object detection, tracks objects, derives semantic events, and routes those events through visual workflows to alerts and external integrations.

Monorepo: `apps/api` (FastAPI control plane), `apps/inference` (ONNX detection service), `apps/studio` (Next.js workflow editor), `packages/shared` (api ↔ inference wire contracts), `ee/` (commercial edition code under `ee/LICENSE`, everything else is Apache-2.0). Documentation lives in the [looksee-docs](https://github.com/okoflow/looksee-docs) repository.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before changing code: it sets the layering, style, test, commit, and pull request rules. `.claude/rules` holds the same rules per area for agents, and `scripts/checks.sh` runs every check CI runs; finish a change with `scripts/checks.sh --fast` passing.
