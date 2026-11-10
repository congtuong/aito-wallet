# Copilot

## Overview
The renderers for the structured results the copilot agent returns. Each
renderer maps one tool result onto a purpose-built UI instead of letting the
chat surface print raw JSON.

## Interface
- `BaseToolRenderer` — the fallback renderer for a tool result with no
  dedicated renderer; props `BaseToolRendererProps` plus `showDebugInfo`.
- `BaseToolRendererProps` — the props contract of the base renderer.
- `BankTransferQrRenderer` — renders a bank-transfer QR tool result; also
  exports `unwrapToolResult`.
- `BankTransferQrRendererProps` — the props contract.
- `CreateExpenseRenderer` — renders a "create expense" tool result.
- `ListExpensesRenderer` — renders a "list expenses" tool result.
- `ReportRenderer` — renders a report tool result.
- Subdirectories:
  - [Helpers](./helpers/EGM.md) — the `isDevEnv` environment helper.
  - [Parts](./parts/EGM.md) — the QR card parts and the payload unwrapping
    helpers.

## Invariants
- A renderer is chosen by tool type; the base renderer is the fallback and must
  degrade to a readable, generic presentation rather than raw JSON.
- The tool result envelope is unwrapped through `unwrapToolResult` (or the
  payload helpers in `parts/`) — a renderer must not reach into the raw result
  shape itself.
- An MCP error payload renders as an error state, never as an empty card.
- The debug panel is rendered only when the `showDebugInfo` prop is true. The prop
  defaults to `isDevEnv()`, so the panel is off in production unless a caller
  explicitly opts in.
- The renderers are presentational with respect to the tool payload, but the
  bank-transfer renderer owns the follow-up actions of its card (confirm, copy,
  open the transfer) because those act on the QR it just received.

## Side Effects
- `BankTransferQrRenderer` issues the follow-up payment calls when the user
  confirms the QR — `paymentApi.requestReview` / `approvePayment` /
  `rejectPayment` for the transfer id — and copies the transfer content to the
  clipboard on request. It performs no navigation of its own.
- Surfaces failures through the `sonner` toast.

## Verification
- Run: `cd frontend && bun test`
