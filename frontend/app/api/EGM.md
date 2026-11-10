# API Routes

## Overview
The App Router route-handler tree. Every HTTP endpoint the browser calls
directly — the ones that do not go through the shared API client package
`lib/api/` — lives here as a `route.ts` file.

The tree currently holds a single endpoint: the CopilotKit runtime bridge.

## Subdirectories & Boundaries
- [CopilotKit](./copilotkit/EGM.md) — the `/api/copilotkit` route handler that
  bridges Next.js to the CopilotKit v2 runtime and the Agno agent backend.
