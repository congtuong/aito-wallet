---
name: module-debt
description: 'Khám phá nợ, settle batch, QR đơn, xác nhận, partial, payment review. Use khi user nói nợ, trả, QR, tất toán, xác nhận, duyệt, chuyển khoản.'
allowed-tools: [get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, list_settlements, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, reject_payment_review, bulk_create_net_settlements]
---

# Module Debt

## Routing (CRITICAL)
- "tôi đang nợ ai bao nhiêu" / "ai nợ tôi" → `get_debt_pairs()` hoặc `get_debts()`.
- "settle hết nợ cho X, gom tất cả thành 1 lần" → `bulk_create_net_settlements(to_member=X)` (NOT `settle_all_debts`).
- "QR settle cho X" / "tạo QR settle" / "settle tất cả với X" / "settle transfer X" → `settle_all_debts(to_member_identifier=X)`.
- "xác nhận batch" / "ok xác nhận" / "xong" → `confirm_settlement(batch_id=last_batch_id)`. NGAY turn, KHÔNG hỏi lại.
- "huỷ batch" / "cancel settlement" → `cancel_settlement(batch_id=last_batch_id)`.
- "QR chuyển khoản cho X" / "tạo QR transfer X" → `list_transfers(to_name=X, status=pending)` → `generate_bank_transfer_qr(transfer_id)`.
- "đã chuyển rồi" / "tôi gửi rồi" → `request_payment_review(payment_id=last_transfer_id)`.
- "ok nhận rồi" / "duyệt" → `approve_payment_review(payment_id=last_transfer_id)`.
- "từ chối" / "chưa nhận" → `reject_payment_review(payment_id=last_transfer_id)`.
- "transfer pending" / "transfer nào partially_paid" → `list_transfers(status=...)`.
- "tổng nợ" / "còn nợ bao nhiêu" → `get_debt_summary()`.

## Chain confirm_settlement
1. `bulk_create_net_settlements` hoặc `settle_all_debts` → trả `batch_id` + `qr_payload`. LƯU `last_batch_id`.
2. User nói "xác nhận" / "ok" / "xong" → `confirm_settlement(batch_id=last_batch_id)` NGAY.

## Chain QR
1. `list_transfers(status=pending, to_name=X)` → lấy transfer.
2. `generate_bank_transfer_qr(transfer_id)` → encode full amount hoặc `remaining_amount`.
3. LƯU `last_transfer_id`.
4. Payer nói "đã chuyển" → `request_payment_review`.
5. Receiver nói "ok nhận rồi" → `approve_payment_review`.

## gotchas
- `bulk_create_net_settlements` = batch gộp nhiều transfer. `settle_all_debts` = QR + batch.
- `get_balance(member_id)`: `balance>0` = credit, `<0` = nợ, `0` = hòa.
- KHÔNG hiển thị raw EMV `qr_payload`. KHÔNG duyệt khi chưa có "đã chuyển".
- `not_linked` (bank config thiếu) → DỪNG.
- Retry cùng tool cùng args tối đa 2 lần.
