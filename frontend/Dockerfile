# Stage 1: Base
# 1.3.x cannot load Next 16's compiled app-page runtime:
# "Expected CommonJS module to have a function wrapper" during `next build`
# (page-data collection for /_not-found). 1.4.3 is what the repo is built and
# tested with locally.
FROM oven/bun:1.4.3-alpine AS base
WORKDIR /app

# Stage 2: Dependencies
FROM base AS deps
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile

# Stage 3: Builder
FROM base AS builder
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Set environment variables for build to placeholders for runtime substitution
ENV NEXT_PUBLIC_API_URL=APP_NEXT_PUBLIC_API_URL_PLACEHOLDER
ENV NEXT_PUBLIC_AGENTS_URL=APP_NEXT_PUBLIC_AGENTS_URL_PLACEHOLDER
ENV NEXT_TELEMETRY_DISABLED=1
RUN bun run build

# Stage 4: Runner
FROM node:20-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

COPY --from=builder /app/public ./public

# Automatically leverage output traces to reduce image size
# https://nextjs.org/docs/advanced-features/output-file-tracing
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

# Copy entrypoint script and make it executable
COPY --chown=nextjs:nodejs entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER nextjs

EXPOSE 3000

ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

ENTRYPOINT ["/entrypoint.sh"]
CMD ["node", "server.js"]
