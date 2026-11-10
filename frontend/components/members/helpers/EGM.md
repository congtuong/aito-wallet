# Members Helpers

## Overview
Pure domain helpers for the members feature. They resolve the pending bank
settlements a member is involved in and compute the greedy settlement plan that
minimises the number of transfers needed to clear all debts.

## Interface
- `getPendingBankSettlementTransfers(transfers, currentMemberId)` — returns the
  transfers the current member still has to act on.
- `MemberBalance` — `{ id, name, netPosition }`; a **positive** net position
  means others owe this member, a **negative** one means the member owes
  others.
- `SuggestedPayment` — `{ fromId, fromName, toId, toName, amount }` — one
  proposed transfer.
- `computeSuggestedPayments(balances)` — the greedy settlement plan.

## Invariants
- `getPendingBankSettlementTransfers` returns an empty array when
  `currentMemberId` is null/undefined — there is no meaningful subset without a
  current member.
- A transfer is included when the current member is the **sender** of a
  `pending` bank transfer, or the **receiver** of a `progressing` one.
- `computeSuggestedPayments` matches the largest debtor with the largest
  creditor and repeats until both sides are exhausted. Greedy matching
  minimises the total number of transfers compared to naive per-pair payments.
- Debtors are members with `netPosition < 0`, creditors are members with
  `netPosition > 0`; members with a zero net position produce no payment.
- The returned payments sum to the total debt, and no member appears as both a
  debtor and a creditor in the same plan.
- Both helpers are pure: they never mutate the arrays or objects they receive.

## Side Effects
- None. Pure functions over plain data; no network, no storage.

## Verification
- Run: `cd frontend && bun test`
