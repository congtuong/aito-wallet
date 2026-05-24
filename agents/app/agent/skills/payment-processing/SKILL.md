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

### Step 1 — Find the pending transfer
```
list_transfers(status="pending", from_name="Bob", to_name="Alice")
```
Find the matching pending transfer UUID in `data.transfers`.

### Step 2a — Bank transfer (QR settlement)
Use the `debt-settlement` skill flow:
1. `generate_bank_transfer_qr(transfer_id="<UUID>")` → get bank info + QR
2. `send_bank_qr(...)` → send QR photo to Telegram
3. After payment: `request_payment_review(payment_id="<UUID>")` → status: `progressing`
4. Receiver confirms: `approve_payment_review(payment_id="<UUID>")` → status: `completed`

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
- If multiple pending transfers exist, ask which one to settle.
- For bank transfers, always use QR flow (`debt-settlement` skill).
- For cash, both parties must confirm (request + approve).
