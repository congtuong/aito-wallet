# courtpay/services/bank_configs

## Overview

CRUD over the `bank_configs` table — the bank accounts a tenant can be paid
into — plus the static Vietnamese bank list that feeds the QR generator. The
router reads are open to every tenant member; the writes are admin/owner
only.

## Interface

### `routes.py`

- `router` — prefix `/api/tenants/{tenant_id}/bank-configs`, tag `bank-configs`.
- `bank_list_router` — prefix `/api`, tag `bank-list`.
- `GET /api/bank-list` → `list[BankOption]` — the available banks for the dropdown.
- `GET /api/tenants/{tenant_id}/bank-configs` → `list[BankConfigResponse]` — all members can read.
- `GET /api/tenants/{tenant_id}/bank-configs/{bank_config_id}` → `BankConfigResponse`.
- `POST /api/tenants/{tenant_id}/bank-configs` → `BankConfigResponse` (201) — admin/owner only.
- `PATCH /api/tenants/{tenant_id}/bank-configs/{bank_config_id}` → `BankConfigResponse` — admin/owner only.
- `DELETE /api/tenants/{tenant_id}/bank-configs/{bank_config_id}` — 204, admin/owner only.
- `_get_service(db)` — the service dependency.

### `service.py`

- `BankConfigService`
  - `list_for_tenant(tenant_id, ...)`
  - `get_for_tenant(tenant_id, bank_config_id, ...)`
  - `create(tenant_id, ...)`
  - `update(tenant_id, bank_config_id, ...)`
  - `delete(tenant_id, bank_config_id, ...)`

## Invariants

- **Reads are open, writes are admin/owner only.** Every mutating route
  depends on `get_admin_member`.
- **Every lookup is tenant-scoped.** A `bank_config_id` from another tenant
  is not found — it is not silently visible.
- The service raises `ValueError` for an invalid BIN and `LookupError` for
  a missing row; the router maps those to HTTP responses. A second
  default bank config is not a conflict — the service clears the previous
  default.
- A tenant may mark one bank config as its default (`is_default`); the QR
  generator falls back to the tenant default when no explicit
  `bank_config_id` is given (see `../payments/EGM.md`).

## Side Effects

- Database reads and writes on `bank_configs` through direct SQLAlchemy
  `select()` statements and `session.add` / `session.delete` (flush only;
  the caller's session commits).
- No outbound network calls.

## Verification

- Run: `cd backend && uv run pytest`
