# Notification Action Parts

## Overview
The presentational pieces of the two notification action handlers: the settle-up
confirmation states and the transfer-approval controls. The handlers in the
parent directory compose these.

## Interface
Settlement confirmation:
- `SettlementLoadingState` — the in-flight placeholder.
- `SettlementBatchSummary` — the batch summary rows.
- `SettlementAlreadyPaid` — the "already paid" terminal state.
- `SettlementConfirmActions` — the confirm / cancel row.

Transfer approval:
- `TransferConfirmState` — the transfer's current state descriptor.
- `TransferApprovalButtons` — the approve / reject button row.
- `TransferApprovalConfirm` — the confirmation step of the approval flow.

## Invariants
- The "already paid" state is terminal: once the settlement is paid, the
  confirm action is no longer offered, and the handler reports completion
  instead of allowing a second confirmation.
- A double submit is impossible in both in-flight windows: while the batch is
  being fetched the handler renders only `SettlementLoadingState` and no action
  row, and while a confirmation is in flight `SettlementConfirmActions` disables
  its button on `isConfirming`.
- The parts are presentational and fully controlled — they receive the state
  and the handlers as props and hold no request state of their own.
- The parts render the amount through the shared VND formatter.

## Side Effects
- None. The parts only invoke the callbacks they are given; the API calls live
  in the handlers.

## Verification
- Run: `cd frontend && bun test`
