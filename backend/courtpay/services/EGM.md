# courtpay/services

## Overview

The business-logic layer of the backend. Every bounded context lives in its
own subpackage with a thin router and a service; the top level of this
package holds only the shared audit-log writer that the domain services
call. Routers stay thin and business rules live here.

## Interface

- `write_activity(db, tenant_id, actor_id, event, payload=None) -> None` — write one audit row for *event*. The row is *appended* but not committed: the caller's session lifecycle owns the transaction, matching `courtpay.shared.activity.log_activity`.
- `_EVENT_ENTITY` — the map from a dot-notation event name to its `(entity_type, entity_id_key)` pair: `pin.changed` → `(member, member_id)`, `pin.reset` → `(member, member_id)`, `share_token.rotated` → `(tenant, tenant_id)`.

### Subpackages

| Subdirectory | Contract | Role |
|---|---|---|
| `agents` | [./agents/EGM.md](./agents/EGM.md) | Agent chat sessions scoped to a tenant and member. |
| `auth` | [./auth/EGM.md](./auth/EGM.md) | Registration, verification codes, OAuth, password recovery, ghost PIN login, PIN management. |
| `bank_configs` | [./bank_configs/EGM.md](./bank_configs/EGM.md) | Tenant bank-account CRUD plus the static Vietnamese bank list. |
| `cache` | [./cache/EGM.md](./cache/EGM.md) | The `CacheService` protocol with in-memory and Redis backends. |
| `cash_outs` | [./cash_outs/EGM.md](./cash_outs/EGM.md) | Shared expenses: line items, split strategies, lifecycle, settlement transfers, notes. |
| `debt_calculation` | [./debt_calculation/EGM.md](./debt_calculation/EGM.md) | The settlement HTTP surface and the pure pairwise net-debt calculator. |
| `events` | [./events/EGM.md](./events/EGM.md) | Event planning, RSVP voting, conversion to a cash-out, the public iCal feed. |
| `members` | [./members/EGM.md](./members/EGM.md) | Membership CRUD, search, archival, per-member PIN, balance arithmetic. |
| `notifications` | [./notifications/EGM.md](./notifications/EGM.md) | Transactional outbox, per-channel dispatchers, the drain worker, read-side queries. |
| `payments` | [./payments/EGM.md](./payments/EGM.md) | Manual payments, bank webhooks, the review flow, VietQR bank-transfer QR. |
| `recurring` | [./recurring/EGM.md](./recurring/EGM.md) | Recurring cash-out templates and their scheduled execution. |
| `reporting` | [./reporting/EGM.md](./reporting/EGM.md) | Summary, monthly breakdown, debt report, CSV export, admin activity feed. |
| `settlements` | [./settlements/EGM.md](./settlements/EGM.md) | Settlement batches, FIFO payment application, netting, bank details. |
| `tenants` | [./tenants/EGM.md](./tenants/EGM.md) | Tenant lifecycle, invite code and PIN, joining, Telegram group linkage. |
| `transfers` | [./transfers/EGM.md](./transfers/EGM.md) | Member-to-member money movement and the debt summary. |

## Invariants

- **Routers are thin.** Every route delegates to a service; no business
  rule lives in a route handler.
- **Domain packages do not import each other's *services* directly.** Where
  one domain needs another domain's service, it goes through a *port*
  module that resolves the other service on demand — `cash_outs/port.py`,
  `settlements/port.py`, `transfers/port.py` — which keeps the three
  service-level cycles out of the import graph. Importing a stateless
  helper module from another domain (balance arithmetic, the split
  strategies, the static bank list) is not a port case.
- **The dot-notation audit taxonomy lives here.** `write_activity` is the
  only writer that derives `entity_type` from an event name via
  `_EVENT_ENTITY`; today the share-token rotation
  (`services/events/ical_routes.py`) is its sole caller. Other domains
  write their audit rows through `courtpay.shared.activity.log_activity`
  with their own action names, and append them without committing, so the
  caller's session owns the transaction.
- **Activity rows are appended, not committed.** The caller's session owns
  the transaction, so an audit row and the change it describes commit
  together.

## Side Effects

- Database reads and writes across every domain table.
- Enqueues notifications on ARQ and dispatches them over Telegram and
  SMTP.
- Reads and writes the shared cache (Redis) for rate limits, the lockout
  counter, the JWT denylist and the debt-summary cache.
- Writes `activity_logs` audit rows.

## Verification

- Run: `cd backend && uv run pytest`
