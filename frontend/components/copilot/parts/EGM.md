# Copilot Parts

## Overview
Presentational building blocks for the bank-transfer QR tool renderer. The
`BankTransferQrRenderer` in the parent directory composes these parts; the
`bank-transfer-qr-payload` module owns the unwrapping of the raw MCP tool
result into a typed payload.

## Interface
- `BankTransferQrAction` — one action button descriptor of the QR card.
- `BankTransferQrActions` — the action row of the QR card.
- `BankTransferQrBody` — the card body that switches between the generating,
  error, and ready states.
- `BankTransferQrDetails` — the detail rows (amount, counterparties, bank).
- `BankTransferQrError` — the error state.
- `BankTransferQrGenerating` — the in-progress placeholder.
- `BankTransferQrImage` — the rendered QR canvas.
- `BankTransferQrTransferContent` — the transfer-specific content block.
- `unwrapToolResult(result)` — unwraps the nested MCP tool result envelope and
  returns the inner payload.
- `isMcpError(result)` — reports whether the unwrapped payload is an MCP error
  envelope.
- `isQrResponse(payload)` — type guard for a QR response payload.
- `extractQrData(payload)` — extracts the QR data from a valid QR response.
- `extractErrorMessage(payload)` — extracts a human-readable message from an
  error payload.
- `extractInitialQrResponse(result)` — returns the QR payload when the unwrapped
  value is a QR response, otherwise `null`.

## Invariants
- `unwrapToolResult` is the only supported way to read a tool result: MCP
  results arrive wrapped and unwrapping them ad hoc elsewhere is a bug.
- `isMcpError` and `isQrResponse` are type guards — they narrow the payload and
  must be used before the corresponding extractor.
- `extractQrData` is only valid after `isQrResponse` returned true; it throws or
  returns `null` on a non-QR payload.
- `extractInitialQrResponse` guards with `isQrResponse` and returns that single
  payload or `null`. It does not scan a result for the first of several QR
  responses.
- The parts are presentational: they receive already-unwrapped data and render
  it; they do not fetch or unwrap tool results themselves.

## Side Effects
- None in the parts and payload helpers — they are pure renderers / pure
  functions over props.
- The parent `BankTransferQrRenderer` performs the network and clipboard work;
  see `../EGM.md`.

## Verification
- Run: `cd frontend && bun test`
