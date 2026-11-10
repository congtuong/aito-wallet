# CopilotKit Route

## Overview
The single route handler that fronts the CopilotKit runtime, mounted at
`/api/copilotkit`. It bridges the Next.js request to the CopilotKit v2
runtime, which in turn talks to the Agno agent backend over the AG-UI
protocol.

Two handler modes are configured from the same runtime instance: a
single-route handler for the chat/stream endpoints and a multi-route handler
for the runtime info endpoint.

## Interface
- `POST` — exported handler; runs the single-route CopilotKit handler over
  the incoming `NextRequest` and returns its `Response`.
- `GET` — exported handler; delegates to the multi-route handler when the
  path ends with `/info`, otherwise returns `404 Not Found`.
- `agnoAgent` — `AgnoAgent` instance pointed at `${AGENTS_URL}/agui`.
- `runtime` — `CopilotRuntime` instance exposing the agent under the
  `badminton-assistant` key.
- `handlerSingle` / `handlerMulti` — `createCopilotRuntimeHandler` results
  for `mode: "single-route"` and `mode: "multi-route"`.
- `AGENTS_URL` — agent base URL from `process.env.AGENTS_URL`, defaulting to
  `http://localhost:8001`.

## Invariants
- The agent key in the runtime map is exactly `badminton-assistant`; the
  CopilotKit client looks that key up by name.
- `GET` only answers `/info`; any other GET path returns `404`.
- The `agnoAgent as any` cast is a type-level bridge only. CopilotKit 1.74
  added `pendingInterrupts` to its `AbstractAgent` contract for HITL flows
  and `@ag-ui/agno` 0.0.6 does not implement it yet. The runtime contract is
  unchanged for this app because no interrupts are used. The cast must be
  dropped once `@ag-ui/agno` exposes `pendingInterrupts`.
- A thrown error inside the POST path is converted into a `500` JSON
  response rather than propagating out of the route.

## Side Effects
- Makes outbound network requests to the Agno agent backend at
  `${AGENTS_URL}/agui`.
- Writes to the console: the POST url, the response status, and any error
  caught in the POST handler.

## Verification
- Run: `cd frontend && bun test`
