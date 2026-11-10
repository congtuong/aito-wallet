# Copilot (Configuration & Action Registry)

## Overview

The Copilot integration layer: the registry that maps backend agent tool calls to React renderers, the runtime URL and auth-header helpers, the panel visibility rules, and the chat attachment configuration.

The renderer components themselves live under `components/copilot/`; this package owns only the configuration and the registry.

## Interface

- `CentralizedCopilotAction` — `{ name, description, parameters?, available?: 'remote' | 'disabled', render }`; the registry entry shape (`copilot-actions.tsx`).
- `COPILOT_ACTIONS: CentralizedCopilotAction[]` — the action registry (`copilot-actions.tsx`).
- `getCopilotRuntimeUrl(): string` — the CopilotKit runtime route, `'/api/copilotkit'` (`copilot.ts`).
- `getAgentName(): string` — the agent identifier, `'badminton-assistant'` (`copilot.ts`).
- `getAuthHeaders(token: string | null): Record<string, string>` — the `Authorization` header for the runtime, or `{}` when there is no token (`copilot.ts`).
- `COPILOT_PANEL_STORAGE_KEY` — `'copilot-panel-open'` (`copilot-panel.ts`).
- `shouldShowCopilotPanel(pathname: string): boolean` — whether the panel belongs on this route (`copilot-panel.ts`).
- `getInitialCopilotPanelOpen(): boolean` — the persisted open state, defaulting to open (`copilot-panel.ts`).
- `persistCopilotPanelOpen(isOpen: boolean): void` — writes the open state (`copilot-panel.ts`).
- `getCopilotImageAttachmentsConfig()` — `{ enabled: true, accept: 'image/*', maxSize: 10485760 }` (`copilot-chat-config.ts`).

## Invariants

- `COPILOT_ACTIONS` is the single registry of frontend-handled agent tools; a new tool that renders in the UI must be added here.
- Every registry entry has a `name` that matches the backend tool name exactly, and a `render` that returns a React element.
- `available` distinguishes a remotely executed tool (`'remote'`) from one that is present but disabled (`'disabled'`).
- `parameters` describes the tool arguments passed to the agent; `required: true` marks a mandatory argument.
- The registry entries reuse the shared renderers: `CreateExpenseRenderer`, `ListExpensesRenderer`, `ReportRenderer`, `BankTransferQrRenderer`, `BaseToolRenderer`. A tool result is unwrapped with `unwrapToolResult` before it is inspected.
- `getCopilotRuntimeUrl()` returns the same-origin `/api/copilotkit` route — the runtime is proxied through the app, not called directly.
- `getAuthHeaders(null)` returns an empty object rather than a malformed header; the runtime must never receive `Bearer null`.
- `shouldShowCopilotPanel` returns `true` only for tenant-scoped routes (`/t/<tenantId>/...`) and `false` for every other route, including the tenant chat route `/t/<tenantId>/chat` (the panel would duplicate the page).
- `getInitialCopilotPanelOpen` defaults to `true` when nothing is stored — the panel is open by default on a fresh browser.
- The persisted value is the string `'true'` or `'false'`; any other stored value reads as closed.
- `persistCopilotPanelOpen` is a no-op during server rendering.
- The image attachment cap is 10 MB (`MAX_IMAGE_ATTACHMENT_SIZE_BYTES = 10 * 1024 * 1024`) and the accepted type is `image/*`.

## Side Effects

- **Storage**: reads and writes `localStorage['copilot-panel-open']`.
- **Rendering**: `COPILOT_ACTIONS` imports renderer components from `@/components/copilot/`, so importing the registry pulls those modules into the client bundle.
- **Console**: none in this package.
- No network calls are made here — the runtime URL and headers are handed to the CopilotKit provider, which performs the calls.

## Verification

- Run: `cd frontend && bun test`
