---
name: payment-processing
description: Record cash payments and guide members through settlement of pending transfers.
---

# Payment Processing Skill

Use this skill when a member wants to settle a debt or record a cash payment.

## When to Use
- "Bob paid Alice 100k cash"
- "I already transferred the money"
- "Tôi đã chuyển khoản rồi"

## Process

### Step 1 — Prefer batch settlement first
If the user wants to settle multiple pending transfers to the same recipient, or says things like "tất toán", "trả hết", "thanh toán toàn bộ" for one recipient, DO NOT start by listing individual transfers.
Use the `debt-settlement` skill flow first:
1. `get_debt_pairs()`
2. `settle_all_debts(to_member_identifier="Alice")`
3. `send_bank_qr(...)`
4. After payment: `confirm_settlement(batch_id="<UUID>")`

If the user says they already transferred after a batch QR was sent, do not create a new batch first.
Reuse the existing batch and move to confirmation:
1. `list_settlements(status="pending")`
2. Find the matching pending batch
3. `confirm_settlement(batch_id="<UUID>")`

### Step 2a — Individual bank transfer (only for one specific transfer)
Use this when the user clearly wants to settle one specific transfer, or when there is only one pending transfer:
1. `list_transfers(status="pending", from_name="Bob", to_name="Alice")` → find the matching transfer UUID
2. `generate_bank_transfer_qr(transfer_id="<UUID>")` → get bank info + QR
3. `send_bank_qr(...)` → send QR photo to Telegram
4. After payment: `request_payment_review(payment_id="<UUID>")` → status: `progressing`
5. Receiver confirms: `approve_payment_review(payment_id="<UUID>")` → status: `completed`

### Step 2b — Cash settlement
If the payer confirms they paid in cash:
```
request_payment_review(payment_id="<UUID>")
```
Then receiver confirms receipt:
```
approve_payment_review(payment_id="<UUID>")
```
This moves status: `pending` → `progressing` → `completed` and updates balances.

### Step 3 — Confirm
Optionally call `get_balance(name="Bob")` to show updated balance.

## No Pending Transfer?
If no pending transfer exists between the two members:
- Check `get_debts()` for the debt overview.
- Transfers are created automatically when closing expenses (`close_expense`).
- Guide the user to close the relevant expense first, which generates pending transfers.

## Additional Tools

### Check Group Debt Summary
```
get_debt_summary()
```
Returns pending transfers count, in-progress count, and total owed.

### Delete a Transfer
```
delete_transfer(transfer_id="<UUID>")
```
Use ONLY when the user explicitly asks to reverse a transfer.

## Response Style
- Keep settlement updates short and next-step oriented.
- Preserve the operational payment tone, but skip extra commentary.

## Best Practices
- If multiple pending transfers exist to the same recipient, prefer batch settlement first.
- Ask which transfer to settle only when the user wants one specific transfer.
- For bank transfers, always use QR flow (`debt-settlement` skill).
- For cash, both parties must confirm (request + approve).
