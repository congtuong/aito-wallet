# courtpay/services/cash_outs

> Domain rules: `docs/domain/money.md`. This file owns this package's symbols
> and local traps only.

## Overview

A cash-out is a shared expense: a set of line items, a split of who owes
what, and the settlement transfers that close the debts. The package is the
largest in the codebase and is decomposed into one module per concern —
validation, line items, shares, transfers, lifecycle, updates, queries,
notes — each a mixin assembled into a single `CashOutService`, plus the
split strategies and the port the recurring flow reads through.

## Interface

### `service.py`

- `CashOutService(CashOutValidationMixin, CashOutLineItemsMixin, CashOutSharesMixin, CashOutTransfersMixin, CashOutLifecycleMixin, CashOutUpdatesMixin, CashOutQueriesMixin)`

### `routes.py` — router prefix `/api/tenants/{tenant_id}/cash-outs`, tag `cash-outs`

- `POST /api/tenants/{tenant_id}/cash-outs` → `CashOutResponse` (201).
- `GET /api/tenants/{tenant_id}/cash-outs` → `PaginatedResponse[CashOutResponse]`.
- `POST /api/tenants/{tenant_id}/cash-outs/validate` → `CashOutValidateResponse` — dry-run a draft: split arithmetic and totals, no writes. Returns *every* problem found instead of failing on the first.
- `POST /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/reopen` → `CashOutResponse`.
- `GET /api/tenants/{tenant_id}/cash-outs/{cash_out_id}` → `CashOutResponse`.
- `PATCH /api/tenants/{tenant_id}/cash-outs/{cash_out_id}` → `CashOutResponse` — only while open or closed, and by an authorized member.
- `DELETE /api/tenants/{tenant_id}/cash-outs/{cash_out_id}` — 204 — only while open and by an authorized member.
- `POST /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/close` → `CashOutResponse`.
- `POST /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/cancel` → `CashOutResponse`.
- `PATCH /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/transfer-ownership` → `CashOutResponse`.
- `GET /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/participants` → `list[CashOutMemberShareResponse]`.
- `_ensure_cash_out_in_tenant`, `_build_cash_out_update_kwargs`, `_cash_out_error_status`, `_cash_out_reopen_error_status` — helpers.

### `notes.py` — router prefix `/api/tenants/{tenant_id}/cash-outs/{cash_out_id}/notes`, tag `notes`

- `POST .../notes` → `NoteResponse` (201).
- `GET .../notes` → `PaginatedResponse[NoteResponse]`.
- `DELETE .../notes/{note_id}` — 204 — only the author or an admin may delete.

### `notes_service.py`

- `NotesService` — `add_note(...)`, `list_notes(...)`, `delete_note(...)`.

### Split strategies

- `SplitStrategy` — `Protocol` with `calculate(...)` (`protocols.py`).
- `EqualSplit` — divides the amount equally among participants; the remainder is distributed 1 to each of the first participants.
- `CustomSplit` — each participant gets a specified amount; the config carries an `amounts` map keyed by participant id.
- `PercentageSplit` — each participant gets a percentage of the total; the config carries a `percentages` map keyed by participant id. `_validate_percentages` requires exactly 100%, `_compute_shares` computes rounded shares, `_apply_rounding_remainder` gives the remainder to the first participant.

### `split_normalization.py`

- `normalize_split_type(config)` — return the split type to apply, or raise for an unsupported one. A missing split type means `equal`.
- `normalize_split_values(values)` — canonicalise a per-member amount/percentage map: member ids to their canonical UUID string form, every value to an int. An empty map means "not provided".

### Mixins

- `CashOutValidationMixin` (`validation.py`) — field-level checks on a draft: the line items, the split configuration and the reported shares.
- `CashOutLineItemsMixin` (`line_items.py`) — normalize the raw line items, compute their shares and write them (with their per-member splits).
- `CashOutSharesMixin` (`shares.py`) — `get_member_shares(...)`; the totals, the discounts and the per-member adjustments.
- `CashOutTransfersMixin` (`transfers.py`) — creating, updating and cancelling the settlement transfers, and the QR the payer shares.
- `CashOutLifecycleMixin` (`lifecycle.py`) — `create`, `validate`, `reopen`, `close`, `cancel`, `delete`.
- `CashOutUpdatesMixin` (`updates.py`) — `update(...)`, `transfer_ownership(...)`.
- `CashOutQueriesMixin` (`queries.py`) — `get`, `get_with_participants`, `list`, `check_can_edit`.

### `port.py`

- `new_cash_out_service(...)` — the cash-out service, resolved on demand. The recurring flow reads through this port so it never reaches into the cash-out service's internals.

## Invariants

- **The split always adds up.** The per-member shares of a cash-out sum to
  the total, with any rounding remainder assigned deterministically (equal
  split: one unit each to the first participants; percentage split: the
  remainder to the first participant).
- **A percentage split must cover exactly 100%** over the selected
  participants; a custom split must cover exactly the selected
  participants.
- **The status machine is respected.** A cash-out can be edited while it
  is open or closed — editing a closed one re-syncs its settlement
  transfers — but it can be deleted only while it is open. Closing
  creates the settlement transfers; closing again is not possible.
- **Reopening a closed or cancelled cash-out withdraws the outstanding
  settlement transfers and recalculates the affected balances.** Re-closing
  creates them again.
- **Cancelling a closed cash-out reverses the balance changes** it caused.
- **Ownership can be transferred** to another member of the tenant.
- **Every cash-out is tenant-scoped.** A cash-out id from another tenant
  raises 404 rather than being served.
- **A note may be deleted only by its author or an admin.**
- **The validate endpoint never writes.** It reports every problem in the
  draft at once so the caller can fix it in one pass.
- **The recurring flow creates a cash-out through the port**, not by
  importing the cash-out service.

## Side Effects

- Database reads and writes on `cash_outs`, `cash_out_line_items`,
  `cash_out_line_splits`, `cash_out_notes`, `transfers` and member
  `balance` columns.
- Closing a cash-out creates settlement transfers and updates balances;
  cancelling or reopening reverses them.
- Enqueues notifications through the outbox (`../notifications/EGM.md`).
  Closing notifies each debtor exactly once (`cash_out_closed`, with their
  share and QR) — the per-split settlement transfers do **not** notify, so a
  three-line bill is one message, not three. An edit that changes what people
  owe sends one `debt_transfer_created` per debtor; a cosmetic edit (title,
  notes) or a re-submit with identical terms sends nothing.
- Writes `activity_logs` rows for the cash-out actions.

## Verification

- Run: `cd backend && uv run pytest`
