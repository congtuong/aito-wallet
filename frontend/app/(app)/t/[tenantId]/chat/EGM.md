# Chat

## Overview
The tenant AI assistant workspace at `/t/{tenantId}/chat`. It is the
full-page version of the Copilot surface: a large chat panel on the left and
a conversation history manager on the right, with a quick-usage guide card
below. It exists for cases the narrow right-hand side panel cannot handle —
long expense breakdowns and long histories.

## Interface
- `ChatPage` — default export; reads `tenantId` from the params promise and
  owns the entrance animation.
- `containerRef` — ref to the page root, used to scope the GSAP entrance.

## Invariants
- `tenantId` is required by both `CopilotChat` and `CopilotSessionManager` —
  the copilot session is scoped to one tenant.
- The chat panel is rendered at the `page` variant, not the side-panel
  variant.
- The page performs no direct network calls of its own; all data access is
  delegated to the copilot components.

## Side Effects
- The `CopilotChat` and `CopilotSessionManager` children talk to the
  CopilotKit runtime at `/api/copilotkit`.
- Runs a GSAP entrance animation on mount, scoped to `containerRef`, and
  skipped when the reader asked for reduced motion.

## Verification
- Run: `cd frontend && bun test`
