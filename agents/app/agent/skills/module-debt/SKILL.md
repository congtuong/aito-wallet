---
name: module-debt
description: Khám phá nợ, settle batch, QR đơn, xác nhận, partial handling, payment review.
tools_used: [get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, list_settlements, bulk_create_net_settlements]
priority_routing:
  - "settle hết nợ cho X" / "tất toán cho X" / "gom thành 1 lần chuyển" / "gom tất cả thành 1 lần" → settle_all_debts(to_member_identifier=X) — LUÔN ưu tiên
  - "tạo N settlement riêng" / "explicit per-pair" → bulk_create_net_settlements
  - settle_all_debts đứng TRƯỚC bulk_create_net_settlements trong priority
examples:
  - user: "tôi muốn settle hết nợ cho Alice, gom tất cả thành 1 lần chuyển"
    seq: [settle_all_debts(to_member_identifier=Alice)]
  - user: "ok xác nhận batch đó"
    seq: [confirm_settlement(batch_id=last_batch_id)]
---

# Module Debt

> **TRIGGER:** "nợ", "trả", "QR", "tất toán", "xác nhận", "duyệt", "chuyển khoản".
> **DO NOT** dùng cho expense creation — route `module-expense`.

Công nợ: discover → settle → confirm. Aggregate dùng `remaining_amount`.

## Trạng thái transfer

```
pending ──request_payment_review──> progressing ──approve──> completed
   └──apply_payment (partial)──> partially_paid (còn nợ remaining)
```

`partially_paid` VẪN LÀ NỢ. KHÔNG coi như completed.

## Sub-flow A — Discover

- `get_debt_pairs` → công nợ gộp theo chủ nợ.
- `get_debts` / `get_simplified_debts` → ròng theo cặp.
- `get_debt_summary` → tổng quan.
- `list_transfers(status?, from_name?, to_name?)` → tra cứu cụ thể.
- `get_balance(name)` → số dư 1 member.

Present bằng tên. `balance < 0` → "nợ X". `> 0` → "credit X". partially_paid → "còn nợ X (tổng Y, đã trả Y-X)".

## Sub-flow B — Batch settle (ưu tiên)

User nói "tất toán" / "trả hết" → dùng `settle_all_debts(to_member_identifier=X)` tự gộp TẤT CẢ transfer còn nợ giữa 2 người, tạo batch + VietQR. Idempotent: batch pending cùng tập → trả batch cũ.

Sau khi user thanh toán: `confirm_settlement(batch_id)`.

## Sub-flow C — Single-transfer QR

`list_transfers(status=pending|partially_paid, ...)` → `generate_bank_transfer_qr(transfer_id)`.
- pending/progressing → QR encode `amount`.
- partially_paid → QR encode `remaining_amount`.
- `paid_amount == amount` → lỗi "no remaining amount".

Sau user pays: `request_payment_review(transfer_id)`. Sau receiver confirm: `approve_payment_review(payment_id)`.

## Pattern: xác nhận sau QR / batch

User nói "xác nhận" / "ok" / "xong" / "duyệt":

1. Check `execution_state.pending_action.last_successful_call.response` → có `batch_id` (từ settle_all_debts gần nhất) hoặc `payment_id`.
2. CÓ batch_id → `confirm_settlement(batch_id=...)` NGAY.
3. CÓ transfer progressing → `approve_payment_review(payment_id=...)` NGAY.
4. KHÔNG có state → hỏi user "Bạn muốn xác nhận batch / transfer nào?".

### Cách lấy batch_id

Sau khi gọi `settle_all_debts` thành công, response JSON có field `batch_id`. LƯU batch_id vào `execution_state.last_batch_id` NGAY TRONG cùng turn (không chờ turn sau). Khi user nói "xác nhận" ở turn sau → đọc `last_batch_id` rồi gọi `confirm_settlement(batch_id=last_batch_id)`.

## Non-recoverable error

Tool trả `success=false` với `error_class` không thể khắc phục (not_linked, permission_denied, not_found):
1. DỪNG retry cùng tool.
2. Surface lỗi gốc + điều kiện khắc phục.
3. Hỏi user bước tiếp.

CẤM retry `generate_bank_transfer_qr` với `not_linked` quá 2 lần.

## Quy tắc cứng

- KHÔNG hiển thị raw EMV payload.
- KHÔNG duyệt khi chưa có tín hiệu tiền đã gửi.
- KHÔNG tự tạo URL QR bên thứ ba.
- LUÔN dùng `remaining_amount` cho aggregate.
- Retry cùng tool cùng args tối đa 2 lần.
