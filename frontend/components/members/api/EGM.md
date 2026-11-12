# Members API Client

## Overview
Transport layer for the members feature. It exposes three namespaces — member
records, settlements, and transfers — over the shared `lib/api/http` client.

## Interface
- `memberApi` — the member client namespace:
  - `memberApi.list(tenantId, ...)` — lists one page of members.
  - `memberApi.listAll(tenantId, filters?)` — walks every server page and
    returns the full roster; use it for pickers and participant lists.
  - `memberApi.me(tenantId)` — the caller's own membership (role + contact);
    never derive the caller from a member-list page.
  - `memberApi.getById(tenantId, memberId)` — fetches one member.
  - `memberApi.create(tenantId, data: MemberCreate)` — creates a member.
  - `memberApi.update(tenantId, memberId, data: MemberUpdate)` — updates a
    member.
  - `memberApi.delete(tenantId, memberId)` — removes a member.
  - `memberApi.listArchived(tenantId, ...)` — lists archived members.
  - `memberApi.restore(tenantId, memberId)` — restores an archived member.
  - `memberApi.resetPin(tenantId, memberId)` — resets a member PIN to a random
    value; returns `{ member_id, pin }`.
  - `memberApi.setMyPin(tenantId, ...)` — sets the signed-in member's own PIN.
  - `memberApi.sendMyPinCode(tenantId)` — emails the PIN reset code; returns
    `{ email_sent }`.
  - `memberApi.setMemberPin(tenantId, ...)` — sets a member's PIN.
- `settlementApi` — the settlement client namespace:
  - `settlementApi.debtPairs(tenantId, memberId?)` — debt edges.
  - `settlementApi.allPairs(tenantId, memberId?)` — returns
    `AllPairsResponse`.
  - `settlementApi.list(tenantId, ...)` — lists settlement batches.
  - `settlementApi.create(tenantId, data: SettlementCreateRequest)` — opens a
    settlement; returns `SettlementQrResponse`.
  - `settlementApi.get(tenantId, ...)` — fetches a batch.
  - `settlementApi.confirm(tenantId, batchId, paidAmount)` — confirms a
    settlement; returns `SettlementBatchResponse`.
  - `settlementApi.simplified(tenantId)` — returns the net debt pairs.
  - `settlementApi.bulkCreate(tenantId, data: BulkCreateRequest)` — opens
    several settlements at once; returns `SettlementQrResponse[]`.
- `transferApi` — the transfer client namespace:
  - `transferApi.list(tenantId, page?, page_size?, status?, search?)` — lists
    transfers.
  - `transferApi.debtSummary(tenantId)` — returns `DebtSummaryResponse`.
  - `transferApi.create(tenantId, data: TransferCreate)` — creates a transfer.
  - `transferApi.delete(tenantId, transferId)` — deletes a transfer.
- `index.ts` — re-exports `memberApi`, `settlementApi`, and `transferApi`.

## Invariants
- `tenantId` is the first argument of every method; the client never infers the
  tenant from a global.
- `settlementApi.confirm` takes the **paid** amount explicitly — the client
  does not recompute it from the batch, so an overpayment is reported to the
  server as-is.
- `memberApi.resetPin` returns the new PIN in the response; the caller is
  responsible for showing it once and never persisting it client-side.
- The client returns parsed JSON and raises `ApiError` on HTTP failures; it
  does not retry or swallow errors.

## Side Effects
- Issues HTTP requests through the shared `request` helper, which attaches the
  bearer token and refreshes the session on a 401.
- Mutating calls change tenant-scoped data on the server (members, settlements,
  transfers, member PINs).
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
