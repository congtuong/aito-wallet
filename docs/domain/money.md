# Money Domain

Everything that moves value: expenses, transfers, settlements, payments,
balances and approvals. Integer VND only; balances are derived.

## Expenses (`cash_out`)

- Splits must add up: equal (remainder to the first participants), percentage
  (exactly 100% over the selected participants), custom (covers exactly the
  selected participants). Rounding remainders go to the first participant(s),
  never disappear.
- Status machine: `open` → `closed`; editing a closed expense re-syncs its
  settlement transfers; delete only while open.
- Closing creates transfers for positive shares (zero shares are skipped);
  reopening withdraws outstanding transfers and recalculates balances;
  cancelling a closed expense reverses the balance changes.
- A close flow can require approval votes (`cash_out_approvals`). A tie is a
  product decision that is not resolved automatically — do not assume a
  two-person approve/reject split closes the expense.
- Ownership (payer) can be transferred to another tenant member.
- `validate` never writes; it reports every problem in one pass.

## Transfers and top-ups

- A transfer with `from_member_id IS NULL` is a top-up: it credits the receiver
  and creates no sender debt. P2P transfers create a debt.
- A webhook-settled transfer is immutable; only manual transfers may be
  edited/deleted, and deleting reverses the balance change.
- Only sender, receiver, or admin/owner may edit. Non-admins see only rows they
  are party to.
- Top-up requests need approval; approval credits the payer, rejection voids
  the request.

## Settlements and payments

- A settlement batch pairs exactly one debtor with one creditor, derived from
  the transfers; creation is idempotent.
- Payments apply FIFO across the pair's outstanding transfers; surplus becomes
  a credit. Cancelling a batch withdraws the request — the debts remain.
- Only the debtor or an admin/owner cancels; archived members are refused.
- Manual payment (`POST /payments`, admin/owner) repays FIFO before recording a
  credit.
- Bank webhook: the secret is per user, the QR payload carries the target id
  (`BM`/`STL` + 32-hex) and is validated by CRC; matching is by that id.
- The QR is stateless — generating it writes nothing.

## Balances

`recalculate` = completed top-ups **to** the member + remaining amounts owed
**to** them − amounts they owe. It runs after create/update/cancel/close/reopen
of any financial record, from backend and MCP alike.

## Recurring and reporting

- Recurring schedules evaluate inline from `next_run` (the ARQ hourly runner),
  never an external scheduler. Firing creates a normal cash-out from the stored
  template; `participant_ids` (JSONB) resolve to members at run time, and a
  participant who left the tenant is tolerated rather than crashing the run.
- Debt simplification (`services/reporting/debt.py`) is a pure algorithm over
  `{from_member_id, to_member_id, amount}` dicts — no database access. CSV
  exports build in memory and join payments, cash-outs, transfers and members.

## Where the code lives

`backend/courtpay/services/{cash_outs,payments,settlements,transfers,members}/`,
`backend/courtpay/services/debt_calculation/`, and the shared ports under
`services/*/port.py`. Record the invariant in the service that owns the rule;
the frontend only displays the ledger.

## Payment dialog demo

[▶ 15-second demo](../media/payments-bank-momo-demo.mp4) of the debtor's
"thanh toán nợ" dialog on a 390×844 phone: VietQR, the bank-app launcher (the
payer picks their own app; five banks land on a prefilled transfer), the
creditor's MoMo receive link, and the `/bank-return` landing the launcher
returns to. Sample data; no real transfer.
