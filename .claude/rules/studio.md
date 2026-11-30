---
paths:
  - "apps/studio/**"
---

# Studio

- Run Studio commands with Bun from `apps/studio`. Biome uses Ultracite to format and lint the code.
- Feature-Sliced Design: `app`, `_pages`, `widgets`, `features`, `entities`, `shared`. Import another slice only through its `index.ts`, and export from `index.ts` only what another slice uses; `bun run lint:fsd` and `bun run lint:unused` (knip) check both.
- React Compiler memoizes: no `useMemo`, `useCallback`, or `memo`, except `useCallback` in a context provider.
- Separate hooks, standalone destructuring, derived values, and the return with one blank line. Keep consecutive related hooks together, and group related calculations such as `isInstalled` and `canInstall`.
- Use the same spacing in handlers between actions with different purposes, such as releasing a camera and navigating. Keep related router calls together.
- Boolean state is `is`, `has`, `can`, or `should` plus an adjective, with the setter named the same way.
- Conditional classes go to `cn()` as an object. A flex or grid parent spaces its children with `gap` or `space-*`; children take no margin utilities.
- Pass props through as they are, without `?? null`; keep one `??` per expression.
- `bun run lint:sg` tests the rules in `apps/studio/config/ast-grep` and applies them to Studio source outside the generated UI.
- Add shadcn components to `src/shared/ui` and leave their code as generated.
- Runtime configuration comes from `RUNTIME_*` variables validated on the server. Never read `process.env` in client code.
- From the repository root, run `scripts/checks.sh --fast studio` before you finish.
