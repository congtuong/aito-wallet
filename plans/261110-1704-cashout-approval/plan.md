---
title: "A cash-out closes when a majority of its participants approve it"
description: "A member can no longer create a self-paid expense and close it alone, manufacturing a debt against the other participants. New cash-outs enter pending_approval; a strict majority of members with a non-zero share must approve before the close path creates settlement transfers. Admins keep an audited override."
type: feature
priority: P1
effort: 3-4d
status: implemented
created: 2026-11-10
branch: main
tags: [backend, frontend, mcp, cashout, security, approval]
---

# A cash-out closes only with a participant majority

## Outcome

Creating an expense no longer creates a receivable. The creator records it,
every member with a non-zero share sees it and can approve or reject, and only
a strict majority of those participants moves it to `closed` — the state where
settlement transfers and balance changes are created. The payer can cancel;
an admin/owner can override with an audit trail. A member who joins and spams
self-paid expenses can no longer manufacture debt alone: each fake expense
needs a majority of its own participants to approve it.

## Constraints

- **Nothing closes from `pending_approval` except the approval threshold or an
  admin override.** The close path (`_sync_settlement_transfers`, balance
  recalculation, notifications) must stay in one place.
- **The voter set is the split snapshot**: distinct `cash_out_line_splits.member_id`
  with `sum(share_amount) > 0` across the cash-out's line items. Membership or
  line-item changes do not silently add voters mid-flight; editing the
  cash-out resets the votes.
- **Strict majority**: `required = n // 2 + 1`. Two participants need both; three
  need two; four need three. No abstention counts as approval.
- **Admins/owners must be able to resolve a deadlock** (inactive or departed
  participants). Their override is audited and visible.
- **Existing data must keep working**: historical `open` cash-outs are
  converted with pre-filled approvals so they can be closed as before.
- **MCP and the agent path must not bypass the gate.** `mcp` currently closes
  through its own DB repository (`mcp/courtpay_mcp/repositories/cash_out_repo.py`),
  not the backend service; that path must enforce the same rule.
- **No new infrastructure.** State and votes live in Postgres; notifications use
  the existing outbox/action framework.
- **Rate limiting is a follow-up, not a substitute** for this change: a spammer
  can still flood approval notifications; that plan is separate.

## Non-goals

- Weighted voting by share amount (member-count majority only).
- Per-line-item voting; the cash-out is approved as a whole.
- Automatic expiry of a pending vote. Admins resolve deadlocks; a timeout can
  be added later without changing the model.
- Approval of **joining** a group. The share-link/PIN and member admission are
  a separate plan.
- Replacing the existing payment-review flow (receiver/admin approves a paid
  transfer). This governs **creating** the debt, not settling it.
- The delete `MissingGreenlet` fix and the 400→403 mapping are required
  prerequisites, tracked in Phase 1, not part of the approval model itself.

## Acceptance criteria

1. A member creates a cash-out with themselves as payer and two other members
   as participants: status is `pending_approval`; it has two voter rows; the
   member cannot close it. After both participants approve, it becomes `closed`
   and the settlement transfers exist.
2. The same cash-out with one approval still does not close; with a strict
   majority it auto-closes; duplicate votes and non-participant votes are
   rejected.
3. A strict majority of **rejections** cancels the cash-out; no transfers are
   created.
4. A cash-out with a single participant (payer only) closes immediately at
   creation — there is nobody else to ask and no debt to create.
5. An admin/owner can close or cancel a `pending_approval` cash-out with an
   override, and the activity log records who did it.
6. Editing a pending cash-out (payer, line items, discount) deletes all votes
   and returns it to `pending_approval` with a fresh tally.
7. Historical `open` cash-outs are migrated to `pending_approval` with an
   approval from every voter; they remain closable by the payer/admin.
8. The MCP close tool cannot close a cash-out that lacks the threshold; it
   returns the pending state or an authorization error.
9. Frontend shows `pending_approval`, the tally (`x of y approvals`), and
   Approve/Reject only to voters; Finance filters/labels understand the status.
10. `cd backend && uv run pytest`, `cd frontend && bun test`, and the MCP suite
    pass; a live two-member test demonstrates the gate end to end.

## Evidence — current state

| Fact | Evidence |
|---|---|
| Any member can create a cash-out for any payer | `services/cash_outs/routes.py` create uses `get_tenant_member` only |
| A member can self-pay and close, manufacturing debt | Live test: member `dung@demo10.dev` → create 201, close 200; a cash-out paid by another member → close 400 "not authorized" |
| Close permission is payer or admin | `services/cash_outs/queries.py:100` `check_can_edit` |
| Close creates `pending` settlement transfers and recalculates | `services/cash_outs/lifecycle.py:236`, `_sync_settlement_transfers` |
| No cash-out rate limit | no limiter in `services/cash_outs/*`; only join (per user) and ghost login (per IP) |
| Statuses are `open / closed / cancelled` | `models/cash_out.py:35`; frontend `lib/types/enums.ts:11` |
| MCP closes through its own repository | `mcp/courtpay_mcp/tools/_expense_close.py:77`, `repositories/cash_out_repo.py:244` |
| Delete is currently broken | Live test: `DELETE /cash-outs/{id}` → 500 `MissingGreenlet` |
| Authz failures map to 400 | `_cash_out_error_status` does not distinguish "not authorized" |

## Design

### Status model

Add `pending_approval`; new cash-outs are created there.

```
pending_approval ──(strict majority approve)──▶ closed
        │
        ├──(strict majority reject)──────────▶ cancelled
        ├──(admin/owner override close)──────▶ closed
        ├──(admin/owner override cancel)─────▶ cancelled
        └──(edit line items/payer/discount)──▶ pending_approval, votes reset
closed ──(reopen)──▶ pending_approval, votes reset
cancelled ──(reopen)──▶ pending_approval, votes reset
```

- `open` is retired for new rows. Migration converts existing `open` rows to
  `pending_approval` and inserts an `approve` row for every voter, so their
  behaviour is unchanged (the payer/admin can close immediately).
- Creation with `required <= 1` (payer is the only positive-share member)
  closes in the same transaction. No approval UI and no transfers.
- The DB `status` default changes from `open` to `pending_approval`.

### Voters and threshold

Compute once per cash-out from the line splits (the union; sum shares across
line items; `sum > 0`; the payer is included only if they have a share).

```
voters = sorted(set(split.member_id for split in splits if share > 0))
required = len(voters) // 2 + 1
```

An absent or archived voter still counts toward `required`; an admin override
is the escape hatch. Editing the cash-out deletes votes and recomputes.

### Data model (migration 041)

```sql
CREATE TABLE cash_out_approvals (
    id uuid PRIMARY KEY,
    cash_out_id uuid NOT NULL REFERENCES cash_outs(id) ON DELETE CASCADE,
    member_id uuid NOT NULL REFERENCES tenant_members(id) ON DELETE CASCADE,
    decision varchar NOT NULL,          -- approve | reject
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    UNIQUE (cash_out_id, member_id)
);
CREATE INDEX ix_cash_out_approvals_cash_out_id ON cash_out_approvals(cash_out_id);
```

- Unique `(cash_out_id, member_id)` makes concurrent final votes race-safe; the
  threshold check and the `closed` transition happen in the same transaction.
- Changing a vote updates the row (allowed while `pending_approval`).
- Add `approval_required` and `approval_count` (or compute from the table) to
  the API response; include the caller's own decision.

### Service

`CashOutApprovalMixin` under `services/cash_outs/`:

- `voters(cash_out) -> list[member_id]` / `required(cash_out)`.
- `cast_vote(cash_out, member_id, decision)`:
  - status must be `pending_approval`; member must be a voter;
  - upsert the row; count approvals/rejections;
  - approvals >= required → `_close_after_approval(cash_out, actor=member_id)`
    (existing close internals, plus an audit event);
  - rejections >= required → `_cancel_after_rejection` (status `cancelled`,
    no transfers);
  - otherwise flush and return the tally.
- `admin_override(cash_out, actor_id, decision, reason)` — requires
  admin/owner; closes or cancels; audit carries `override`.
- `create`: status `pending_approval`; if `required <= 1`, close immediately.
- `update` (line items/payer/discount): only `pending_approval`; delete
  approvals; recompute required; keep pending.
- `reopen`: closed/cancelled → pending; delete approvals; status pending.
- `delete`: pending only; creator/payer/admin (same as today) — and fix the
  `MissingGreenlet` first so the admin can reverse abuse.

Cache invalidation: reuse the existing `tenant:{id}:*` clear after a vote that
closes/cancels; a vote that does not change status still changes the response,
so the cash-out detail is not cached; no change needed beyond the existing
close path.

### API

- `POST /api/tenants/{tenant_id}/cash-outs/{cash_out_id}/approve` and
  `/reject`, body `{}` (the member is the caller). Only voters; `pending_approval`.
  Response: `CashOutResponse` with the tally.
- `POST /{cash_out_id}/close` becomes admin/owner override only; the payer can
  close only when the threshold is already met (idempotent) or via admin.
- `POST /{cash_out_id}/cancel` — payer/creator/admin? Keep admin; the payer can
  cancel their own pending expense.
- `POST /{cash_out_id}/reopen` — admin/owner (and the existing creator/payer
  permission if retained) → pending, votes reset.
- `DELETE /{cash_out_id}` — pending only; fix the 500; map authz failures to
  **403**.
- Response fields: `approvals_required`, `approvals_count`,
  `rejections_count`, `my_decision` (when the caller is a voter), and the
  existing `line_items` so the UI can show each voter's share.

### Notifications

- On create (required > 1): enqueue `cash_out_approval` to every voter, with
  approve/reject actions in `notif_metadata`, following the existing
  `NotificationActionRenderer` / handler pattern.
- On threshold: notify the payer and all participants (closed) or all
  participants (cancelled), reusing the existing cash-out close messages.
- On override: notify the participants that an admin closed/cancelled it.

### Frontend

- `lib/types/enums.ts`: `CashOutStatus` gains `pending_approval`.
- `components/cash-out/parts/cash-out-detail-*`: status badge/label/tone; a
  vote panel (`x of y approved`, each voter's share, Approve/Reject for the
  caller); a close button only for admin/owner (or threshold met).
- `components/cash-out/parts/CashOutManagementCard.tsx`: `pending_approval` is
  the editable/pending state instead of `open`.
- Finance page/tab counts, filters, and `finance-status` labels understand the
  new status.
- Notification handler for `cash_out_approval` with Approve/Reject actions.
- `lib/types` cash-out response: add the tally fields.

### MCP and agents

- `_expense_close.py` and `CashOutRepo.close_and_update_balances` must reject a
  close unless the cash-out is admin-overridden or the approval threshold is
  met. Add MCP `approve_expense` / `reject_expense` tools and a status/tally in
  the expense detail. Update tool descriptions and any agent prompts that
  assume closing is immediate.
- Prefer having the MCP call the backend API for these actions; if it keeps its
  own DB path, it must query the same approval table and enforce the same
  threshold. Document this in `mcp/courtpay_mcp/repositories/EGM.md`.

## Phases

### Phase 1 — Prerequisites and model

- Fix `DELETE /cash-outs/{id}` (`MissingGreenlet`) and map authz failures to 403.
- Add `CashOutApproval` model and migration 041 (table, status default, backfill
  approvals for existing `open` rows).
- Update the model's status comment/default; add the frontend enum.
- Tests: migration/backfill, delete, 403.

### Phase 2 — Service and transitions

- Voter set, threshold, cast_vote, auto-close, auto-cancel, admin override.
- Create/update/reopen/delete status rules; votes reset on edit.
- Audit events for approve/reject/override; reuse close internals.
- Unit tests: threshold math (`n=1..10`), duplicates, non-voter, concurrent
  final votes, edit resets, reopen, majority reject, override.

### Phase 3 — API and notifications

- Approve/reject endpoints; close becomes admin override; response tally.
- Notification `cash_out_approval` + action handler; close/cancel/override
  notifications.
- Router tests: permissions, statuses, 403, idempotency, duplicate votes.

### Phase 4 — Frontend

- Status label/badge, vote panel with shares, admin close, pending counts.
- Notification action renderer; finance filters/counts; portal detail.
- Tests: status helpers, vote panel permissions, notification actions.

### Phase 5 — MCP and agents

- Enforce the gate in the MCP close path; add approve/reject tools; update
  tool descriptions, `EGM.md`, and agent prompts.
- MCP tests for the blocked close and threshold close.

### Phase 6 — Verification

- Live test with two member accounts: create as A (payer) with A+B participants;
  A cannot close; B approves; status remains pending with 1 approval; A approves
  (or a third voter), closes; transfers exist. Majority reject cancels.
- Admin override close/cancel; edit resets votes; legacy open cash-out closes.
- Full backend/frontend/MCP suites.

## Risks

- **Deadlock with inactive voters.** Admin override is the release valve; no
  timeout in this version. A 2-participant expense needs both.
- **Social engineering** still works if enough participants approve a false
  expense; the UI must show each member's share and the line items clearly.
- **Notification spam** remains; rate limiting is a follow-up.
- **Migration**: converting `open` to `pending_approval` changes API/UI
  assumptions; the backfill approvals keep historical rows closable.
- **MCP bypass**: the MCP has its own DB path; if it is not updated in the same
  change, a tool call can still close without votes.
- **Concurrency**: two voters approving at once; the unique row + transaction
  must make the threshold transition idempotent.
- **Archived voters** still count in the denominator; admins resolve.

## Open questions

- Should a **rejection majority** cancel automatically, or require an admin
  decision? Default in this plan: auto-cancel at a strict majority.
- Should the payer's own share count as an approval at creation, or must the
  payer vote too? Default: the payer's creation is not a vote; if the payer is
  a voter, they approve explicitly.
- Is a 7-day admin-review timeout wanted in v1? Default: no timeout; admins
  can act at any time.


## Implementation notes

- Backend: migration 041, `CashOutApproval`, `services/cash_outs/approvals.py`,
  approve/reject routes, strict-majority auto-close/cancel, admin override,
  audit events, approval notifications with approve/reject actions.
- Event conversion now creates a pending cash-out; voters approve before the
  settlement transfers are created.
- Frontend: `pending_approval` enum, tally fields, detail vote card, admin
  close, pending counts/labels, portal detail vote card, notification actions.
- MCP: `cash_out_approvals` model, pending create, close threshold gate with
  admin override, `approve_expense` / `reject_expense` tools, pending
  detail tally; reopen/edit reset the vote set.
- Verification: backend cash-out/approval/event tests (61 passed), MCP suite
  (140 passed), frontend typecheck + bun tests (444 passed), live two-member
  API + portal flow (pending → 1 approval → closed → transfer).
