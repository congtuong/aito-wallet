# Members Types

## Overview
Domain type module for the members feature. It declares the member records, the
settlement/batch shapes, and the activity-log shape shared with the activity
feature.

## Interface
- `MemberCreate` — the create-member request body.
- `MemberUpdate` — the update-member request body.
- `MemberCreateResponse` — the response of a member creation.
- `MemberResponse` — a member record (name, phone, role, remaining debt, …).
- `DebtPair` — a directed debt edge between two members.
- `TransferInPair` — a transfer that belongs to a debt pair.
- `SettlementBatchResponse` — a settlement batch and its settlement rows.
- `SettlementQrResponse` — the settlement payload that backs a settlement QR.
- `SettlementCreateRequest` — the body used to open a settlement.
- `SettlementScope` — the scope a settlement is opened over (for example a
  member subset).
- `NetDebtPair` — a simplified net debt pair.
- `BulkCreateRequest` — the body used to open several settlements at once.
- `DebtSummaryResponse` — the aggregate debt summary of a tenant.
- `AllPairsResponse` — the full set of debt pairs of a tenant.
- `ActivityLogResponse` — one activity-log entry (entity type, action enum,
  actor, timestamp).
- `index.ts` — re-exports the module's types.

## Invariants
- `MemberResponse.remaining_debt` is an integer VND value; the dashboard pie
  chart only includes members whose value is greater than zero.
- A member's phone number is their identifier for the group share portal — a
  member without one cannot sign in, and the member form refuses to save
  without it.
- `DebtPair` is directed (`from` owes `to`); consumers must not swap the
  direction when rendering.
- `ActivityLogResponse.action` is an open string: it carries the backend's
  uppercase action enums (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …) on some rows
  and the dot-notation event names (`share_token.rotated`, `member.archived`,
  `member.restored`) on others. The friendly labels live with the component
  that renders the feed — `components/activity/ActivityEntry.tsx` — not in the
  finance status helper.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
