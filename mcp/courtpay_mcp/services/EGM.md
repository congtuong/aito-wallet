# Services

## Overview

Business logic shared across the MCP tool layer. Currently the package holds a
single concern: recomputing a member's balance from the transfer ledger.

## Interface

- `recalculate(session, member_id) -> int` — recomputes a member's balance from scratch and writes it onto the `TenantMember` row.

The balance formula implemented by `recalculate`:

```text
balance = SUM(completed topups to member)
        + SUM(remaining amount of pending/progressing/partially_paid settlements received by member)
        - SUM(remaining amount of pending/progressing/partially_paid settlements sent by member)
```

A "topup" is a transfer with `from_member_id IS NULL` and `status == "completed"`.

## Invariants

- The balance is **derived**, never authoritative: it is a recomputation of the transfer ledger, so it can be rebuilt at any time and must never be incremented ad hoc.
- Only `pending`, `progressing` and `partially_paid` settlement transfers count toward an unsettled balance, and a `partially_paid` transfer contributes only its remaining amount (`amount - paid_amount`), the same amount the settlement views report; `completed`, `rejected`, and `cancelled` transfers do not.
- A transfer with `from_member_id IS NULL` is a topup credit and is only counted when its status is `completed`.
- The recomputation is scoped to a single member; callers are responsible for recalculating every affected member after a multi-party mutation (for example, both sides of a transfer).
- `recalculate` flushes but does **not** commit — the caller owns the transaction boundary.

## Side Effects

- Writes `TenantMember.balance` in the database and flushes the session.
- Issues aggregate `SELECT sum(...)` queries against the `transfers` table.

## Verification

- Run: `cd mcp && uv run pytest`
