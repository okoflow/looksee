ARG NODE_IMAGE=node:26-slim
ARG BUN_IMAGE=oven/bun:1.4.5-slim

FROM ${BUN_IMAGE} AS bun

FROM ${NODE_IMAGE} AS base

ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun

WORKDIR /repo/apps/studio

FROM base AS deps

COPY apps/studio/package.json apps/studio/bun.lock apps/studio/bunfig.toml ./

RUN --mount=type=cache,id=bun,target=/root/.bun/install/cache bun install --frozen-lockfile --ignore-scripts

FROM base AS builder

ENV NODE_ENV=production

COPY --from=deps /repo/apps/studio/node_modules ./node_modules
COPY apps/studio/ ./

RUN bun run build

FROM ${NODE_IMAGE} AS runner

ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000

WORKDIR /app

COPY --from=builder --chown=node:node /repo/apps/studio/.next/standalone ./
COPY --from=builder --chown=node:node /repo/apps/studio/.next/static ./.next/static
COPY --from=builder --chown=node:node /repo/apps/studio/public ./public

USER node

EXPOSE 3000

CMD ["node", "server.js"]
