# courtpay/services/debt_calculation

## Overview

The settlement-facing half of the debt subsystem: the HTTP surface for
reading debt pairs and driving settlement batches, plus the pure
pairwise-net-debt calculator. The service itself follows SRP strictly — it
computes net debts and performs no side effects; creating and completing
settlements belongs to `../settlements/EGM.md`.

The package deliberately does not re-export `DebtCalculationService` from
its `__init__.py` — a package that imports its own submodule, while that
submodule imports back into the package, adds a level to every dependency
chain. Import the class from `service.py`.

## Interface

### `routes.py` — router prefix `/api/tenants`, tag `settlements`

- `GET /api/tenants/{tenant_id}/settlements/all-pairs` → `AllPairsResponse` — both debtor-side and creditor-side pairs for a member.
- `GET /api/tenants/{tenant_id}/settlements/debt-pairs` → `list[DebtPairResponse]` — aggregated debt pairs for a member.
- `GET /api/tenants/{tenant_id}/settlements/simplified` → `list[NetDebtPairResponse]` — pairwise net debts for the tenant (who pays whom, minimal transactions).
- `GET /api/tenants/{tenant_id}/settlements` → `list[SettlementBatchResponse]`.
- `POST /api/tenants/{tenant_id}/settlements` → `SettlementQrResponse` — get-or-create a settlement batch (idempotent) and generate its QR.
- `POST /api/tenants/{tenant_id}/settlements/bulk-create` → `list[SettlementQrResponse]`.
- `GET /api/tenants/{tenant_id}/settlements/{batch_id}` → `SettlementQrResponse`.
- `POST /api/tenants/{tenant_id}/settlements/{batch_id}/confirm` → `SettlementBatchResponse`.
- `POST /api/tenants/{tenant_id}/settlements/{batch_id}/cancel` → `SettlementBatchResponse`.
- `_resolve_settlement_scope_member_id`, `_ensure_settlement_batch_visible`, `_ensure_admin_settlement_scope`, `_ensure_can_confirm_settlement`, `_resolve_pairs_target_member_id`, `_credit_pairs_to_debt_pair_responses`, `_batch_to_response`, `_batch_paid_at`, `_batch_transfer_ids`, `_batch_remaining_amount` — scope and serialization helpers.

### `service.py`

- `DebtCalculationService`
  - `get_pairwise_net_debts(tenant_id, ...)` — compute the pairwise net debts between members.

## Invariants

- **A member sees their own debt pairs by default.** An admin may pass
  `member_id` to read another member's pairs; a non-admin may not.
- **Bulk creation honours the scope.** `scope="self"` creates batches only
  where the current member is the debtor; `scope="tenant"` is admin-only
  and creates batches for every net pair.
- **Confirming a settlement is restricted to the debtor, the creditor, or
  an admin.** Anyone else is refused.
- **Cancelling a batch withdraws the request, not the debt.** The
  underlying transfers keep their status — the money is still owed, only
  the request to settle it is withdrawn.
- **A batch is created idempotently.** `POST /settlements` returns the
  existing batch for a pair rather than creating a duplicate.
- `_credit_pairs_to_debt_pair_responses` flips the credit pair's
  counterparty into the `DebtPairResponse` convention, so a pair reads the
  same way from either direction.

## Side Effects

- Database reads and writes on `settlement_batches`, `transfers` and the
  member rows needed to build the responses.
- The calculator itself (`DebtCalculationService`) is pure — it reads the
  balance inputs and returns the net pairs without writing.
- Notification side effects (a settlement-confirmed message) originate in
  `../settlements/EGM.md`, not here.

## Verification

- Run: `cd backend && uv run pytest`
