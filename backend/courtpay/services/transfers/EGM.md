# courtpay/services/transfers

> Domain rules: `docs/domain/money.md`. This file owns this package's symbols
> and local traps only.

## Overview

Money moving between members: a `Transfer` row is the unit of debt, and
this package owns creating, completing, editing, deleting and reading them,
plus the debt summary the UI shows. The package is decomposed into leaf
modules (activity, recalculation, validation) that the service imports one
way, so the service and its mixins never import each other.

## Interface

### `service.py`

- `TransferService(TransferSummaryMixin, TransferNotificationsMixin, TransferUpdatesMixin)`
  - `create(...)` — create a transfer between members.
  - `complete(...)` — mark a transfer as completed.
- `_build_transfer_record` — build the `Transfer` row for a new transfer.

### `routes.py` — router prefix `/api/transfers`, tag `transfers`

- `POST /api/transfers/{tenant_id}` → `TransferResponse` — create a new transfer between members.
- `GET /api/transfers/{tenant_id}/debt-summary` → `DebtSummary` — the aggregated debt summary for a tenant.
- `GET /api/transfers/{tenant_id}` → `PaginatedResponse[TransferResponse]` — filtered for non-admins. `TransferResponse` carries `cash_out_title` (the split's expense) alongside `cash_out_id`, so a client can name the charge without a second lookup.
- `GET /api/transfers/{tenant_id}/member-history?member_id=&months=6` → `list[TransferResponse]` — the member dashboard's window: transfers the member was party to that were **created or settled** inside `months`, plus every still-open transfer of any age. Unpaginated on purpose: it is bounded by time and open debt, and paging it either samples a page (dropping in-window rows) or downloads years of settled history. Staff may pass another `member_id`; other roles always read their own.
- `POST /api/transfers/{tenant_id}` creates a **`pending`** debt, never a settled one. A member-fabricated `completed` record would forge a payment between two people; the receiver (or an admin) is the one who completes it. The service also rejects a non-positive amount and any party that is not a live, non-archived member of `tenant_id` (`_assert_valid_amount`, `_assert_members_in_tenant` in `validation.py`), because a foreign member id was otherwise written under the caller's tenant while their own balance was debited.
- `PATCH /api/transfers/{tenant_id}/{transfer_id}` → `TransferResponse` — update a manual transfer. **The payer may only edit the description**; the receiver may approve (`completed`) or refuse (`rejected`) a `pending`/`progressing` transfer; admins/owners may change anything. The amount and every other transition move money between two people, so they need an admin — otherwise a debtor could erase their own debt (status `completed`, or `amount = 1`) without the receiver ever approving it.
- `DELETE /api/transfers/{tenant_id}/{transfer_id}` — 204 — delete a transfer and reverse the balance changes.

### `summary.py`

- `TransferSummaryMixin`
  - `get_debt_summary(...)`, `list(...)`, `list_for_member(...)`, `list_for_cash_out(...)`
- `_summary_cache_key` — build the cache key of a tenant's (optionally member-scoped) summary.

### `updates.py`

- `TransferUpdatesMixin`
  - `update(...)`, `delete(...)`

### `notifications.py`

- `TransferNotificationsMixin` — tells a debtor that a transfer was recorded.
- `notify_debtor_batch_settlement(...)` — the public entry point for that
  message; callers that create several transfers in one operation (the
  cash-out close / edit paths) call it once per debtor so one bill is one
  message.
- `_build_debt_notification_message` — build the title and body of the new-debt notification.

### `validation.py`

- `_assert_transfer_completable` — ensure a transfer may be completed.
- `_assert_transfer_update_allowed` — ensure a transfer exists in the tenant and is editable.
- `_assert_valid_transfer_participants` — ensure the sender, receiver and creator are consistent.
- `_assert_valid_transfer_status` — ensure the status is one of the known states.
- `_assert_transfer_deletable` — ensure the transfer is manual (not webhook-settled).
- `_assert_actor_in_tenant` — ensure the actor exists in the tenant and is not archived.
- `_assert_transfer_changes_allowed` — change-aware authorization for an update: admin/owner first, then the payer/receiver, then the field rules (`APPROVAL_STATUSES`, `APPROVABLE_STATUSES`).

### `port.py`

- `TransferReads` — `Protocol` describing what the cash-out flow needs to read from transfers (`list_for_cash_out`).
- `SqlTransferReads` — the SQL implementation of `TransferReads`.
- `new_transfer_service(...)` — the transfer service, resolved on demand.

### `activity.py`

- `log_activity(...)` — record an activity row; resolved through `transfers.service` at call time so a patch of that name takes effect.

### `recalculate.py`

- `recalculate(...)` — recalculate a member's balance; resolved through `transfers.service` at call time so a patch of that name takes effect.

## Invariants

- **A webhook-settled transfer is immutable.** It is the source of truth
  for a real bank movement, so it cannot be updated or deleted — only
  manual transfers can.
- **Only the sender, the receiver, or an admin/owner may edit a transfer.**
- **Deleting a transfer reverses the balance changes** it caused.
- **The sender, receiver and creator must be consistent** with each other
  and with the tenant; a transfer whose participants do not line up is
  refused.
- **A non-admin's transfer list is filtered** to the rows they are
  party to.
- **The balance is derived, not stored independently of the transfers.**
  `recalculate` rebuilds it from the transfer rows.
- **The cash-out flow reads transfers through the `TransferReads` port**,
  never by importing the transfer service — creating a transfer still goes
  through the transfer service, because that is where the balance rules
  live.

## Side Effects

- Database reads and writes on `transfers` and member `balance` columns.
- Recalculates member balances after a create, complete, update or delete.
- Enqueues the new-debt notification through the outbox
  (`../notifications/EGM.md`).
- Writes `activity_logs` rows through `activity.py`.
- The debt summary is cached under a tenant-scoped key
  (`_summary_cache_key`).

## Verification

- Run: `cd backend && uv run pytest`
