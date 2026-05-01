---
name: debt-settlement
description: Generate QR codes, request payment reviews, approve/reject payments, and manage debt settlement.
---

# Debt Settlement Skill

Use this skill for bank transfer settlement, payment verification, and QR generation.

## When to Use
- "Tạo mã QR để chuyển khoản"
- "Tôi đã chuyển, kiểm tra giúp"
- "Duyệt khoản thanh toán này"
- "Xem ai đang nợ ai"
- "Tổng hợp công nợ"

## Debt Overview

### Get Simplified Debts
```
get_debts()
```
Returns minimized debt relationships (e.g., "Bob owes Alice: 100,000 VND").

### Get Debt Summary
```
get_debt_summary()
```
Returns pending transfers count, in-progress count, and total owed.

### Get Full Financial Report
```
get_summary()              # category breakdown + totals
get_monthly_report()       # month-by-month breakdown
```

## Response Format

All payment tools return a structured envelope:
```
# Success
{"success": true, "message": "...", "data": { ... }}

# Error
{"success": false, "message": "error detail from backend"}
```
Always check `success` first. If `false`, show `message` to the user and stop.

## Bank QR Settlement Flow

### Step 1 — List Bank Accounts
```
list_bank_configs()                          # all
list_bank_configs(bank_name="Vietcombank")   # search by bank name
```
Returns `data.configs` with available bank accounts. Note the `config_id` of the target account.

### Step 2 — Generate QR
```
generate_bank_transfer_qr(transfer_id="<UUID of pending transfer>")
```
Bank account is resolved automatically: tenant default config → receiver's personal bank info.
Returns envelope with `data` containing:
- `transfer_id`, `amount`, `description`, `transfer_content`, `status`
- `bank_bin`, `bank_account_number`, `bank_account_name`
- `qr_payload` — VietQR EMV string (frontend renders as QR image)

The frontend `BankTransferQrRenderer` displays the QR image, bank details, and action buttons automatically.

**Error cases** (`success: false`):
- Transfer is not `pending` or `progressing` — only these statuses can generate QR
- Transfer not found or not owned by this tenant

### Step 3 — Request Review (payer confirms they sent money)
```
request_payment_review(payment_id="<transfer UUID>")
```
Returns `{"success": true, "message": "Payment review requested", "data": {"id", "status", "amount"}}`.
Changes transfer status: `pending` → `progressing`. Notifies the receiver.

### Step 4 — Approve (receiver confirms money received)
```
approve_payment_review(payment_id="<transfer UUID>")
```
Returns `{"success": true, "message": "Payment approved", "data": {"id", "status", "amount"}}`.
Changes status: `progressing` → `completed`. Updates balances.

### Reject (receiver says money not received)
```
reject_payment_review(payment_id="<transfer UUID>")
```
Returns `{"success": true, "message": "Payment rejected", "data": {"id", "status", "amount"}}`.
Changes status: `progressing` → `rejected`.

## Full Settlement Process Example
1. `get_debts()` → returns `data.debts: [{from_name, to_name, amount}]`
2. `list_transfers(status="pending", from_name="Bob")` → find pending transfer UUID in `data.transfers`
3. `generate_bank_transfer_qr(transfer_id="<UUID>")` → bank info auto-resolved, show QR + details to Bob
4. Bob pays → `request_payment_review(payment_id="<UUID>")` → status becomes `progressing`
5. Alice checks → `approve_payment_review(payment_id="<UUID>")` → status becomes `completed`, balances updated

## Notifications
Check pending payment notifications:
```
list_notifications(member_identifier="Alice", unread_only=true)
list_notifications(member_identifier="Alice", type="payment")  # filter by type
mark_notification_read(member_identifier="Alice", notification_id="<UUID>")
mark_all_notifications_read(member_identifier="Alice")
```

## Notes & Activity
Add discussion to an expense:
```
add_note(cash_out_id="<UUID>", author_name="Alice", content="I already paid this")
list_notes(cash_out_id="<UUID>")
```

View recent activity:
```
get_activity_log(limit=10)
get_activity_log(action="created", entity_type="cash_out")    # filter by action/entity
```

## Best Practices
- Always show the debt overview before generating QR.
- Check `success` field on every tool response — if `false`, relay `message` to user and stop.
- Guide the user through the full review flow (QR → request review → approve).
- Use `get_balance` after approval to confirm balance update.
- If a payment is disputed, use `reject_payment_review` and discuss via notes.
- When listing transfers to find one for QR, filter by `status="pending"` — only pending/progressing transfers can generate QR.
