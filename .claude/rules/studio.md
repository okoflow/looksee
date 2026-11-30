---
paths:
  - "apps/studio/**"
---

# Studio

- Feature-Sliced Design: `app`, `_pages`, `widgets`, `features`, `entities`, `shared`. Import another slice only through its `index.ts`, and export from `index.ts` only what another slice uses; `bun run lint:fsd` and `bun run lint:unused` (knip) check both.
- React Compiler memoizes: no `useMemo`, `useCallback`, or `memo`, except `useCallback` in a context provider.
- Boolean state is `is`, `has`, `can`, or `should` plus an adjective, with the setter named the same way.
- Conditional classes go to `cn()` as an object. A flex or grid parent spaces its children with `gap` or `space-*`; children take no margin utilities.
- Pass props through as they are, without `?? null`; keep one `??` per expression.
- The rules above are ast-grep rules in `apps/studio/config/ast-grep`; `bun run lint:sg` runs them with their tests.
- Add shadcn components to `src/shared/ui` and leave their code as generated.
- Runtime configuration comes from `RUNTIME_*` variables validated on the server. Never read `process.env` in client code.
- Run `scripts/checks.sh --fast studio` before you finish.
