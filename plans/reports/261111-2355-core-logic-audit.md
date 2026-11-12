# Core-logic audit — ledger, splits, settlements

Date: 2026-11-11
Scope: `backend/courtpay` money paths (splits → cash-out close → transfers →
settlements → balances → summaries). Written from an adversarial
member/operator point of view: what a normal user hits by accident, and what a
griefer can make the ledger do.

**Outcome:** every defect that could silently move, erase, or misreport money
was reproduced, fixed, and pinned with a regression test.
**Non-goals:** cosmetic/UX redesign, dependency upgrades, and the items under
"Open" below that need a product decision.

## Method

1. Read the split, close, transfer, settlement, balance, and summary code
   paths end to end.
2. Property-fuzz the arithmetic against the real services on in-memory SQLite
   (`/tmp/logic_fuzz.py`, not committed): split conservation, line-item and
   cash-out discounts, FIFO payment application, balance recomputation,
   approval thresholds.
3. Fix what failed; re-run the fuzz until it reported `failures=0`.

## Fixed

| # | Severity | Defect | Evidence | Fix |
|---|---|---|---|---|
| 1 | High | Percentage split produced **negative shares**. `round()` per participant plus "remainder to the first participant" overshot: 2 VND split `[0,26,26,26,22]` → `[-1,1,1,1,0]`. The negative share is persisted, shown to the member, and makes the cash-out unclosable (`TransferService.create` rejects non-positive amounts). | Fuzz line `pct-negative: pcts=[0,26,26,26,22] total=2 -> [-1,1,1,1,0]` and the same shape through `CashOutService`. | `cash_outs/percentage_split.py` now allocates by largest remainder (floor + leftover to the largest fractional parts, stable tie-break). Percentages are validated non-negative. |
| 2 | High | **Refusing a payment erased the debt.** `PaymentService.reject` set status `rejected`, which is excluded from balances, debt lists, and (the frontend hides it) the finance feed. A receiver saying "the money never arrived" deleted the charge. | `services/payments/reviews.py` (`reject`), `models/member` balance query filters, `frontend/app/(app)/t/[tenantId]/finance/page.tsx:126,142`. | A debt (`from_member_id` set) returns to `pending` — the claim is declined, the debt stands. A top-up request still ends `rejected` (nothing was owed). |
| 3 | High | The receiver could **PATCH an expense share to `rejected`**, erasing an approved debt without touching the payment flow. | `transfers/validation.py` allowed `rejected` from `pending`/`progressing` for any transfer. | Refused for split-derived transfers (`split_id is not None`) with a message pointing to the review flow or an admin adjustment. Manual requests remain refusable. |
| 4 | Medium | **Debt summary served stale "no debts".** The summary is cached per tenant for 600 s; only the payments and transfer services invalidated it. Closing, editing, reopening, deleting, or re-assigning a cash-out — the actions that create and move debts — left the old answer in place for ten minutes. | `transfers/summary.py` (cache key + `expire=600`), `grep clear_pattern` showed no cash-out path. | `CashOutService` accepts a cache, clears `tenant:{id}:*` on close/cancel/reject-out/reopen/delete/edit/ownership, and passes it to the transfer service it spawns. Routes build the service through one `_service()` factory. |
| 5 | Low | Negative `custom_amounts` / `percentages` passed the event validators (they only checked keys and the sum) and died in the split layer as a 500. | `services/events/conversion.py` validators. | 422 with an explicit message; `CustomSplit` and `PercentageSplit` also reject negative inputs directly. |
| 6 | Low | `SettlementBatch.remaining_amount` (`total - paid`) is wrong after a partial payment because `total_amount` is re-summed to the outstanding amount. Unused, but a trap for the next reader. | `models/settlement.py`, `settlements/batches.py:_update_batch_totals`. | Deleted; the comment records why, and that routes derive the remainder from linked transfers. |
| 7 | High | **A bill smaller than the group could not close.** `_sync_settlement_transfers` created one transfer per split, skipping only the payer, and the transfer service rejects `amount <= 0`. Any expense whose rounding left a participant at zero (2 VND across five people, `[0,26,26,26,22]`, total below the participant count) raised during close and stayed pending forever. | `services/cash_outs/transfers.py` (`_create_split_transfer`), `TransferService.create` amount guard. Found while re-checking the report against the lifecycle: the earlier pass's claim that zero shares were already skipped was wrong. | Zero-share splits are skipped (their transfer, if any, is cancelled like the payer's). Verified by `tests/test_tiny_amount_close.py`: create → approve → close for both the equal and the percentage shape. |
| 8 | High | **Ownership transfer left a stale credit.** `transfer_ownership` set `paid_by` first, then recalculated only the members the *new* terms name. A payer who fronted the bill without playing (not a participant) was no longer in that set, so the resync moved the debts to the new payer while the old payer's persisted balance kept the credit. | `cash_outs/updates.py:transfer_ownership`, `queries.py:_get_affected_member_ids` (`{paid_by} ∪ split members`). Proved by reverting the fix: the old payer's balance stayed `200000`. | Capture the affected ids before mutating and recalculate `before ∪ after`. Regression: `tests/test_cash_out_ownership.py` (closed expense, payer not a participant, asserts persisted balances and that only `binh → an` stays open). |

Earlier in the same session: recurring expenses clamped month-end dates and
the fuzz's failing split cases are pinned in `tests/test_split_math.py`.

## Verified clean

- Equal and custom splits: sum == total, non-negative, for 0…123 456 VND and
  1…7 participants.
- Cash-out totals: Σ line discounts and the cash-out discount equal
  `total_amount`; 60 random item sets had no negative split.
- Full close lifecycle for those 60 item sets and 12 percentage edge cases:
  every one closed, every transfer positive, Σ transfers == total − payer's
  own share, and exactly the positive non-payer shares got a transfer.
- FIFO: paid amounts never exceed transfer amounts; a payment never exceeds
  the batch; overpayment becomes a credit transfer.
- Balance formula (`top-ups + received − sent`) matched the recomputed value.
- Approval threshold `n // 2 + 1`, zero-share members excluded from voters,
  sole-payer expenses auto-close.
- Authorisation: non-admins cannot change amounts or mutate statuses except
  receiver approve/refuse; delete reverses balances; merge cancels
  source↔target self-transfers.
- Netting arithmetic (both directions) preserves the net debt; cancelling a
  net batch leaves the net debt pending (verified, no data loss).

## Open — needs a product decision, not a patch

1. **Net settlement records unpaid money as paid.** `create_net_settlement`
   marks every original transfer `completed` with `paid_amount = amount` while
   no money moved; only the synthetic transfer is actually owed. Balances stay
   correct (originals drop out, the net counts), and cancelling the batch keeps
   the net debt — but reports and any reconciliation read the originals as
   settled cash. Options: a `netted` status that reports ignore, or exclude
   `source="net_settlement"`-netted originals from the statement builder.
2. **A two-voter tie never resolves.** With two voters, one approve + one
   reject leaves `approvals_required = 2` unreachable in both directions, so
   the expense waits for an admin forever. A two-person tenant has no dispute
   path in the UI.
3. **`progressing` transfers are rewritten by an edit.** A claim under review
   has its amount and creditor overwritten when the payer edits the expense;
   approving an old screenshot then settles a different amount.
4. **Orphaned claims survive a split deletion.** `_cancel_orphaned_transfers`
   only cancels `pending`; a `progressing` transfer for a deleted split stays
   claimable.
5. **`GET /members` recalculates and writes.** The list handler calls
   `remaining_debt` and `credit` per member; `credit` runs `recalculate`,
   which writes each member's balance inside a read (`members/members.py:66-70`,
   `members/balance.py:80-83`). Correct, but 2 queries + 1 write per member on
   every list, and a write conflict surface for concurrent lists.

## Acceptance evidence

- `uv run pytest -q -p no:randomly` — **788 passed** (full backend suite, 4m).
- New regressions: `tests/test_split_math.py`, `tests/test_transfer_rejection.py`,
  `tests/test_debt_summary_cache.py`, `tests/test_tiny_amount_close.py`,
  `tests/test_cash_out_ownership.py`, `TestConvertSplitValidation` in
  `tests/test_events.py`.
- `/tmp/logic_fuzz.py` — `checks=1262 failures=0` (8 failures before the
  fixes; 153 when the close lifecycle was first asserted). The cash-out section
  closes every generated expense instead of deleting it, and the tenant-wide
  invariant `Σ member balances == Σ top-ups` (zero here) is checked before and
  after an ownership handover.
- Report: `plans/reports/261111-2355-core-logic-audit.md`.

---

# Audit trail — who did what

Follow-up pass (same day) on the question "do we record and show *who* created
a cash-out, a transfer, a settlement?"

## What was already recorded

| Action | Row written | Actor |
|---|---|---|
| Cash-out created / closed / cancelled / reopened / vote | `activity_log` (`entity_type="cash_out"`) | `created_by` column + the acting member on each row |
| Cash-out edited | `activity_log` `updated` | the authenticated editor (was: **not logged**) |
| Cash-out ownership handed over | `activity_log` `transferred` | the requester, with `from`/`to` member ids (was: **not logged**) |
| Cash-out deleted | `activity_log` `deleted` | the authenticated deleter (was: the original creator) |
| Transfer created (manual) / updated / completed / auto-cancelled | `activity_log` (`entity_type="transfer"`) | `created_by` / acting member |
| Transfer deleted | `activity_log` `deleted` | the authenticated admin (was: the creditor) |
| Cash payment recorded (applied or pure top-up) | `activity_log` (`entity_type="payment"`) | the authenticated admin; the member whose balance moved is in `changes.member_id` (was: the member, and a pure top-up logged **nothing**) |
| Payment verified / approved / rejected | `activity_log` (`entity_type="payment"`) | acting member |
| Settlement created / cancelled / completed | `activity_log` (`entity_type="settlement"`) | the member who opened it |
| Recurring created / updated / deleted / executed | `activity_log` | acting member |
| Member created / joined / archived / restored / merged | `activity_log` | actor |

## Gaps found and closed

1. **The API never returned the actor's name.** `ActivityResponse` carried only
   `member_id`, so both the admin feed and the finance activity list rendered
   the entity ("Expense") instead of a person. `GET /api/activity/{tenant}` now
   joins `TenantMember` and returns `member_name`.
2. **The admin feed showed raw action keys with no actor.** `ActivityEntry`
   rendered "created" + a timestamp. It now reads "An · created · Expense",
   keeping the raw key for machine-matching and the change summary below.
3. **Settlement creation was not audited at all** — only cancellation and
   completion were. Both `get_or_create_batch` and `create_net_settlement` now
   write a `settlement` / `created` row naming the member who opened it.
4. **Settlement transfers were logged as if the expense creator made them.**
   Closing an expense inserted one `transfer`/`created` row per debtor,
   attributed to the cash-out's creator even when someone else closed it.
   `TransferService.create(..., log_creation=False)` is now used by the cash-out
   flow; the single cash-out `closed` row names the member whose vote closed it.
5. **Several mutations attributed the wrong member, or none.**
   `CashOutService.update` / `transfer_ownership` wrote no audit row at all;
   cash-out deletion used the original creator, transfer deletion the creditor,
   and `POST /payments` dropped the admin's identity so the top-up's
   `created_by` (and the new UI label) named the receiver. Each now takes an
   explicit actor from the route and the tests assert `admin ≠ creator`.
6. **The UI never showed a creator.** Cash-out detail now reads
   "Booking · Created by An · Created on 10/11/2026"; transfer and payment rows
   carry "Created by …" (payments needed `created_by` added to
   `PaymentResponse`).

### Attribution rules now enforced by tests

`tests/test_activity_log.py::TestAdminActorAttribution` builds a tenant where
the creator, the admin and the member whose balance moves are three different
people, then asserts:

- editing someone else's expense logs the **editor**, with only the fields that
  actually changed (re-saving the unchanged form adds no row);
- handing over an expense logs the **requester** with the from/to member ids;
- deleting an expense logs the **deleter**, not the creator;
- deleting a transfer logs the **admin**, not the creditor;
- recording cash for a member records the admin in the top-up's `created_by`
  and in the payment activity row, with the member kept in
  `changes.member_id`.

### Evidence

- `uv run pytest -q -p no:randomly` — **799 passed**, including every
  attribution test and the last edit-log change.
- `bun test` (frontend) — 472 passed; `tsc --noEmit` clean.

## Residual limits

- A member archived (not merged) still resolves to "Unknown member" in the
  feed — the join finds a name only while the row exists.
- The settlement card lists the two parties, not who opened it; the opener is
  in the activity feed.
- `MemberActivityTimeline` names no actor on purpose: it is one member's
  history, so the actor is the member.

## Still not audited (deliberate)

- Event create / vote / close-voting: no money moves; conversion is audited
  through the cash-out it creates.
- Webhook-settled transfers: the bank event is the actor, recorded by
  `settled_by_webhook_id`.
- Views, exports and logins: out of scope for this feed.

---

# Second audit round — limits, auth, races

## Backend

| # | Severity | Defect | Evidence | Fix |
|---|---|---|---|---|
| 9 | High | **Leaving a tenant erased debts.** `TenantService.leave` hard-deleted the membership row; every ledger FK is `ON DELETE SET NULL`, so a debtor discharged their balance by leaving, other members' credit detached silently (no recalculation), and the last owner could leave an ownerless tenant. | `services/tenants/service.py:474-476`, `migrations/versions/020_archived_at_and_fk_set_null.py` | Archives the membership, refuses while `remaining_debt`/`credit` ≠ 0, refuses when the caller is the last active owner, writes a `left` activity row. Route maps the rules to 400. |
| 10 | Medium | **Cross-tenant note deletion.** `delete_note` loaded the note by id alone; the route only checked access to the cash-out *in the path*, so an admin could pass a note id from another tenant's expense. | `services/cash_outs/notes_service.py:68`, `notes.py:96` | The note is selected with `cash_out_id` from the path (404 otherwise). |
| 11 | Medium | **Foreign payer persisted when a discount rode along.** `paid_by` validation sat in an `elif` chain, so `PATCH {paid_by, discount_amount}` skipped it; the bogus payer then broke every later close/settlement. | `services/cash_outs/updates.py` (`_apply_update_changes`) | `paid_by` is validated before any field is applied. |
| 12 | Medium | **Payments list exposed every member's deposits.** `GET /payments` ignored the caller's role and trusted a caller-supplied `member_id`. | `services/payments/routes.py:58-76` | Non-admins are scoped to their own member id. |
| 13 | Low | **Tenant-wide debt graph to every member.** `GET /settlements/simplified` returned all pairs and amounts. | `services/debt_calculation/routes.py:92-96` | Non-admins see only pairs that involve them. |
| 14 | Medium | **Amounts could overflow `int4`.** No upper bound on line prices, quantities or transfer amounts: a 3 000 000 000 VND input reached the INSERT and died as a 500 with SQL in the traceback. | `models/*.py` (`Integer`), `cash_outs/validation.py`, `transfers/validation.py` | `shared/money.py` (`MAX_VND`, `MAX_LINE_QUANTITY`), enforced on line items, subtotals, cash-out totals, transfer create and update. |
| 15 | High | **No throttle on password login or reset mail.** PIN login had rate limits; email+password login and `forgot-password` did not — unlimited guessing and a free mail bomb. | `routers/auth.py:66`, `routers/password.py` | Login 10/15 min per account + 30/15 min per IP; forgot-password 3/h per address + 10/h per IP; reset 20/h per IP. 429 with `Retry-After`. |

Verified clean in this round: row locks on votes, event conversion, batch payment application and the outbox; webhook secret verification plus the partial unique index on provider transaction ids; QR generation limited to the parties or an admin; cash-out visibility scoping; event host checks; settlement scope admin gating; PIN set/reset admin-only.

## Frontend

| # | Severity | Defect | Evidence | Fix |
|---|---|---|---|---|
| 16 | High | **Stale detail load could act on the wrong expense.** The sheet reused for row A and row B had no cancellation: A's response could land last and approve/close/delete ran against A while B was on screen. Cancelling only the initial load was not enough — the actions and the post-save refresh still published with raw setters after their `await`. | `components/cash-out/CashOutDetailPanel.tsx:94-127, 205-223`, `components/cash-out/parts/cash-out-detail-actions.ts` | The panel owns the currently displayed id; every publication that follows an `await` (reload, approve/reject/close/cancel/transfer, transfer approve/reject, note add/delete, post-edit refresh) checks `isStale(id)` first. Regression: `parts/__tests__/cash-out-detail-actions.test.ts` (deferred A resolving after switching to B publishes nothing; removing the guard fails 2 of 3). |
| 17 | High | **Double approve after a second row finished.** One `isProcessing` slot was shared; finishing A cleared B's lock while B was still running. | `lib/hooks/use-finance-actions.ts:38-46` | Per-row in-flight set exposed as `isProcessing(id)`; regression test in `lib/hooks/__tests__/use-finance-actions.test.tsx`. |
| 18 | Medium | **A failed refetch blanked the money lists** (looked as if records vanished right after an action). | `components/finance/hooks/use-paginated-data.ts:62-67` | Keeps the last good page, exposes `error`. |
| 19 | Medium | **Settlement summary never refreshed** after a payment, so the paid debt stayed on the metric strip. | `components/finance/SettleTab.tsx:79,255` | `refreshSummary()` runs on settlement success. |
| 20 | Medium | **Recurring pause/delete could fire twice**, leaving the visible state out of sync with the server. | `RecurringTab.tsx`, `RecurringTabItemCard.tsx`, `RecurringDeleteDialog.tsx` | Per-item busy guard + disabled buttons. |
| 21 | Low | **Note list clobbered on concurrent writes** and the delete button had no in-flight guard (second 404 toast after success). | `cash-out-detail-actions.ts`, `CashOutDetailPanel.tsx` | Functional state updates; one delete at a time. |
| 22 | Medium | **Post-payment refresh failure was silent**, leaving the "pay" button for a debt just settled. | `cash-out-detail-actions.ts:42-62` | Toast on failure; the user is told to reload before paying again. |

## Evidence

- Backend: full suite **814 passed** after the authz/money/throttle batch
  (definitive re-run after the note-binding change also green).
- New tests: `test_money_limits.py` (6), `test_auth_throttling.py` (3),
  `test_authz_scoping.py` (6).
- Frontend: `bun test` **477 passed**, `tsc --noEmit` clean; new tests
  `lib/hooks/__tests__/use-finance-actions.test.tsx` (2) and
  `components/cash-out/parts/__tests__/cash-out-detail-actions.test.ts` (3).

---

# Red-team pass — "what can one member break?"

Played the adversary inside one tenant: a normal member who wants to pollute the
ledger, spam the group, or extract data; plus the account-level attacker.

## Fixed in this pass

| # | Severity | Vector | Why it worked | Fix |
|---|---|---|---|---|
| 23 | Medium | **HTML/phishing injection into Telegram DMs.** A member name, expense title or transfer description is interpolated into a message sent with `parse_mode=HTML`. | `notifications/dispatchers.py` — only `email_templates.py` escaped. A name like `<a href="https://evil">Trả tiền</a>` rendered as a live link in someone else's DM. | Every user-controlled value is `html.escape`d at render time (title, message, member name, CTA label, bank details, href); only our own `<b>`/`<a>` survive. Regression tests in `test_notification_dispatchers.py`. |
| 24 | Medium | **One-request work / unbounded payloads.** `line_items` had no count cap, strings no length, and transfer/note/convert bodies were unbounded. | `schemas/cash_out.py`, `transfer.py`, `cash_out_note.py`, `recurring.py`, `event.py` | 100 line items per expense, 200-char titles/descriptions, 4000-char notes, 2048-char URLs, 500-char transfer description, amounts ≤ `MAX_VND`. 422 before any work. |
| 25 | Medium | **Notification/email spam.** Creating an expense or a debt request notifies every participant on in-app + Telegram + email. There was no cap, so one member could flood a whole club (and the provider bill) in a loop. | `cash_outs/routes.py`, `transfers/routes.py`, `cash_outs/notes.py` had no limiter | `shared/throttles.py`: 30 expenses/h, 30 debt requests/h, 120 notes/h per member → 429 + `Retry-After`. |

## Accepted as product decisions (documented, not bugs)

1. **Pending debt requests move the displayed balance before anyone accepts.**
   A member can create a pending transfer *from themselves* (the route forces
   that for non-admins) to any other member; the victim's balance shows a
   credit they never agreed to. It is cancellable by an admin and creates no
   money, but it is a griefing surface: consider hiding unaccepted requests
   from the balance and showing them as "requests" only.
2. **`GET /members` exposes every member's phone and email to every member.**
   Directory behaviour, but it is also the input to ghost-login PIN guessing.
3. **Login distinguishes `email_not_verified` / `password_not_set`** — an
   account-existence oracle, deliberate for the recovery flow.
4. **The join code is the only gate to a tenant's membership** (`token_urlsafe(8)`
   ≈ 64 bits, join attempts limited per user). Anyone who sees the link can join
   and read the member list, though expense details stay participant-scoped.
5. **Fan-out cost scales with participant count** (`30 expenses × N members`):
   the cap is per writer, and the outbox worker drains 100 rows per tick. Add a
   per-tenant daily ceiling if email spend matters.

## Verified resistant

- Cross-tenant reads/writes (IDOR): every mutating handler re-derives the tenant
  from the row; notes, expenses, transfers, batches and payments all check it.
- Ledger tampering by a debtor: the receiver (or admin) must approve; the payer
  cannot move a transfer's status or amount.
- Webhook forgery: per-user secret + constant comparison + unique index on
  `(user_id, provider, provider_transaction_id)` (replays are marked duplicate).
- Brute force: PIN and password login, register/resend codes, join attempts and
  the new write caps are all rate-limited.
- SQL injection: SQLAlchemy expressions only; no string-built SQL found.
- XSS: no `dangerouslySetInnerHTML`; note/title text renders as text.
- Open redirect: `?next=` is resolved against the current origin and reduced
  to its normalised path (`lib/navigation/safe-next.ts`). The earlier
  prefix-check claim in this report was **wrong**: `?next=%2F%5Cevil.example`
  decodes to `/\evil.example`, which passes
  `startsWith("/") && !startsWith("//")` but normalises to
  `https://evil.example/` when Next hands it to `new URL(href, location.href)`.
  Regression: `lib/navigation/__tests__/safe-next.test.ts` (backslash variants,
  scheme-relative host, absolute external URL, `javascript:`/`data:`).
- JWT: algorithm pinned, refresh and access secrets distinct, type claim checked.

## Red-team evidence

- Frontend (open-redirect fix): `bun test` → **483 passed**; `tsc --noEmit` clean.
- Backend: `uv run pytest -q -p no:randomly` → **820 passed** (all fixes above,
  `ruff --select F` clean on the touched files).
- Frontend: `bun test` → **477 passed**, `tsc --noEmit` clean.
- New regressions: Telegram escaping (2), write caps + oversized payload (2),
  plus the earlier scoping/limits/throttle suites.

---

# P2P transfer removed — every dong goes through an invoice

Decision: a free-standing member-to-member transfer is unnecessary and was the
source of the confusion (an IOU that nobody asked for, then a receipt that did
not settle anything). **All money now moves through invoices.**

## What was deleted

- `POST /api/transfers/{tenant}` (member-facing creation) and the `requested`
  status with its transition guard, creation allowlist entry, `TransferCreate`
  schema, `CREATE_TRANSFER` throttle and the `transfer_request` /
  `transfer_confirmed` notifications (backend and CTA label).
- Frontend: the "Send P2P Payment" quick action (dashboard, share portal), the
  transfer mode of the create form, `transferApi.create`, the accept/decline
  buttons and their hook methods, the dashboard "awaiting confirmation" card,
  the `requested` label/tone and every related i18n key.
- Tests that pinned the removed feature.

## What a member sees now

| Intent | Path |
|---|---|
| Owe / be owed | a closed invoice (cash-out) creates the debt rows |
| "I transferred my share" | the debt row's own action → `progressing` → the creditor approves → `completed` (debt cleared) |
| Record cash a member handed over | admin `POST /payments` (`record_manual`): applied FIFO to that member's **outstanding invoice debt only**. No debt ⇒ 400; amount above the debt ⇒ 400 (no credit is minted) |
| Settle several debts at once | settlement batch / QR (unchanged) |

Transfers still exist as rows (created by invoices, settlements, top-ups and
webhooks); what is gone is the member-initiated creation path.

### Invoice-only cash recording

`record_manual` used to mint a `completed` top-up credit (`from_id = NULL`)
when the member owed nothing, and for any excess over the debt — money entering
the ledger with no invoice behind it, reachable from the retained "record cash"
button. Now:

- provenance is enforced, not assumed: the cash path keeps only transfers with
  `cash_out_id IS NOT NULL`, so a pending row with no invoice behind it (legacy
  data, admin tampering) cannot be paid;
- no outstanding invoice debt → `ValueError("No outstanding invoice debt …")`;
- amount above the outstanding debt → `ValueError("… exceeds the outstanding debt")`;
- input guards (amount ≤ 0, foreign member, archived member) run **first** so the
  caller gets the real reason;
- `_create_topup_credit` is deleted; nothing in the cash path can create a
  free-standing credit. Bank-verified top-ups (a real receipt) are unchanged.

Tests: `tests/test_invoice_only_cash.py` (4, route-level: no invoice → 400 and
no rows; **orphan pending transfer → 400 and untouched**; above debt → 400 and
debt untouched; within debt → settled against a real create→approve→close
invoice),
`test_payments.py` (2 rewritten), `test_overpayment_underpayment_flow.py` step 6.
`test_integration`, `test_tenant_isolation`, `test_authz_scoping` and
`test_activity_log` were adapted: cash no longer yields a top-up row, so receipt
rows are seeded through the service, and the attribution test now settles an
invoice debt with the admin as the recorded actor.
Frontend copy now says "Record Cash Payment … applied to the outstanding invoice
debt" and surfaces the server's reason instead of a generic failure.

### Small cleanups shipped with this removal

- `expired` removed from the transfer status allowlists: nothing ever wrote it,
  so it was an API value that could be set and never cleared.
- `partially_paid` got a real label and tone (`Đã trả một phần` / amber) — it
  used to fall back to raw English with a slate badge.
- Payments status mismatch fixed: `PaymentService.verify` writes `completed`,
  but the UI compared `verified` — the confirmed-receipts total was always 0,
  the badge showed an untranslated "Completed", and the history filter offered a
  value the API never returns. Totals, labels, tones, variants and the filter
  union now use `completed`. The regression fixture uses the real wire value
  (reverting the filter fails the test).
- The cash form no longer takes `currentMember` (dead prop since it stopped
  offering P2P creation).

## Consequences to know

- Any pre-existing `requested` row (feature never shipped) would sit at zero
  balance and have no UI action; an admin can delete it.
- `POST /api/transfers` now 405s — the web app is the only client in this repo
  and no longer calls it.
- Header totals and balances are unchanged in meaning: expenses total counts
  closed invoices, payments total verified claims, transfers total completed
  rows; balances count only owed states.

## Evidence

- Backend: **844 passed** across the whole suite, run in three batches over the
  same 85 test files (299 + 240 + 305) because a single run is OOM-killed by the
  host (12.4 GB/15 GB used by other workloads, 9 GB swap). Includes the P2P
  removal, invoice-only cash with provenance enforcement, the adversarial
  hardening above, and the tests that build a real closed invoice.
- Frontend: **482 passed**, `tsc --noEmit` clean, `bun run lint` 0 errors.
- Frontend `bun test` **480 passed**, `tsc --noEmit` clean, `bun run lint`
  0 errors (70 pre-existing warnings); the removed-mode tests were deleted with
  the feature.
- The notification deep-link tests were retargeted to types that still exist
  (`cash_out_created` / `cash_out_approval`) — the resolution fix they pin is
  still needed by the event-conversion deep link.

---

# Adversarial sweep — current tree

Fresh pass over what a normal member, a griefer and an account attacker can
still do after the P2P removal and invoice-only cash.

## Hardened in this pass

| Severity | Vector | Fix |
|---|---|---|
| Low | **Webhook key compared with `==`** — a provider secret should not be recoverable from response timing | `hmac.compare_digest` in `sepay.validate` |
| Low | **Phishing attachment**: `attachment_url` accepted `javascript:` / `data:` / `file:`; rendered as a link inside the member's sheet | `NotesService` requires `http(s)://`; regression in `test_cash_out_notes.py` |
| Medium | **OAuth handoff cookies were long-lived bearer tokens.** `/api/auth/google/callback` set `token` and `refresh_token` with `httponly=False` (the SPA must read them) and the access-token lifetime. Nothing deleted them, so both sat in `document.cookie` after the page consumed them. | `Max-Age=120` + `Secure` on https. Only the **refresh** copy is expired by `/oauth-callback`, after `saveSession` persisted it: the `token` cookie is the session cookie `middleware.ts` and `session-bootstrap` read, and logout clears it. The handoff is cached in a ref so a React **StrictMode** effect replay still signs in — clearing synchronously (the first attempt) bounced users to `oauth_failed`. Regression: `app/oauth-callback/__tests__/oauth-callback.test.tsx` (StrictMode replay lands on the tenant route, `token` survives; the regressed version fails the test). |
| Nit | `tenant_admin` was staff on every other route but treated as a plain member by the transfer list (over-restriction) | staff set now includes `tenant_admin` |

| Medium | **Unbounded rate-limiter memory from unauthenticated requests.** `RateLimiter` created one bucket per `(action, key)` and never dropped it; `forgot-password` checked the per-email bucket *before* the per-IP one, so an attacker rotating fresh addresses allocated a bucket per request even after every response was 429. nginx's `auth_limit` regex did not cover that path. | IP bucket checked first (short-circuit, no email allocation); `MAX_BUCKETS` with a stale sweep, and a saturated map refuses a *new* key instead of allocating (fail closed, memory bounded). Capacity is also **per action** (`MAX_BUCKETS_PER_ACTION = 2_000`): the public signup endpoints key on caller-supplied emails, so their keys can no longer consume the whole map and 429 unrelated logins. `register/send-code` and `resend-code` got app-level per-IP gates (20/h, 30/h) checked first; nginx `auth_limit` regex widened to `forgot-password|reset-password`. Tests: `tests/test_rate_limiter.py` (hard bound, stale sweep, 20 fresh emails after IP exhaustion leave the bucket count unchanged — reverting the order grows it 11 → 31; one saturated action leaves another able to allocate; saturating signup keys then a valid-form login returns 401, not 429). |

## Verified resistant (code read, not assumed)

- **IDOR / tenant scoping**: every list and detail path re-derives the tenant
  (`_ensure_cash_out_visible`, `list_for_member` for non-staff transfers,
  `get_batch_for_tenant`, `_load_verifiable_transfer`); payments list and
  simplified debts are role-scoped; activity feed is admin-only.
- **Round-trip auth**: refresh tokens rotate one-time (`assert_refresh_not_revoked`),
  carry `password_version`, and PIN sessions refresh as PIN sessions with no
  scope widening.
- **Webhook authenticity and provenance**: per-user secret, constant-time
  compare, unique `(user, provider, txn)` index, and matching restricted to
  debts that user may attest to.
- **Money fabrication**: no member path creates debt or credit — debts come from
  closed invoices; cash applies only to invoice-backed rows; over-limit cash is
  refused; the report totals count confirmed rows only.
- **Notification injection**: every user value is `html.escape`d at the Telegram
  boundary; fan-out writes are throttled.
- **Frontend**: no `dangerouslySetInnerHTML`, `?next=` origin-checked, tokens in
  the `Authorization` header (no cookie CSRF surface).

## Still open (product decisions, ranked)

1. **Admin `PATCH /transfers` can change `amount`** — the last way to raise a
   debt without an invoice. Recommended: drop `amount` from `TransferUpdate`;
   corrections go through the invoice (re-approval).
2. **Net settlement marks originals `completed`** although no money moved, so
   "transferred" reports overcount. Needs a `netted` status + restore on cancel
   (schema change).
3. **`GET /members` recalculates every balance on read** (2 queries + 1 write per
   member, per request) — write amplification a griefer can hammer; and
   `GET /cash-outs/validate` plus vote flipping are unthrottled (cheap, bounded
   writes).
4. **Directory PII**: `/members` exposes phone + email to every member; login
   distinguishes `email_not_verified` / `password_not_set` (account oracle).
5. **2-voter tie**: one approve + one reject leaves the invoice pending forever;
   no `disputed` state, admin close is the only exit.
6. **Recon/config surface**: `/docs` + `/openapi.json` are enabled; CORS reads
   `CORS_ORIGINS` with `allow_credentials=True` — pin both per environment.
