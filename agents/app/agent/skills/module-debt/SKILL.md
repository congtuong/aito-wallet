---
name: module-debt
description: 'Khám phá nợ, settle batch, QR đơn, xác nhận, partial, payment review. Use khi user nói nợ, trả, QR, tất toán, xác nhận, duyệt, chuyển khoản.'
allowed-tools: [get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, list_settlements, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, reject_payment_review, bulk_create_net_settlements]
---

# Module Debt

## Routing (CRITICAL — đọc kỹ trước khi gọi tool)
- "tôi đang nợ ai bao nhiêu" / "ai nợ tôi" → `get_debt_pairs()` hoặc `get_debts()`.
- "settle hết nợ cho X" / "tất toán cho X" / "gom nợ thành 1 lần cho X" → `bulk_create_net_settlements(scope="self")` — KHÔNG `settle_all_debts`. Đây là gộp batch KHÔNG có QR. (Tool nhận `scope`, không có `to_member`.)
- "tạo QR settle cho X" / "QR chuyển khoản cho X" / "settle tất cả với X" (có chữ "QR" hoặc "tạo QR") → `settle_all_debts(to_member_identifier=X)`. Có batch + QR.
- "xác nhận batch" / "ok xác nhận" / "xong" → `confirm_settlement(batch_id=last_batch_id)`. NGAY turn, KHÔNG hỏi lại.
- "huỷ batch" / "cancel settlement" → `cancel_settlement(batch_id=last_batch_id)`.
- "QR chuyển khoản cho X" / "tạo QR transfer X" → `list_transfers(to_name=X, status=pending)` → `generate_bank_transfer_qr(transfer_id)`.
- Nhiều transfer pending → chọn transfer MỚI NHẤT (theo thời gian tạo) và tạo QR luôn. KHÔNG hỏi user, KHÔNG list lại.
- "có bao nhiêu transfer pending" / "chuyển khoản nào chờ thanh toán" / "transfer chưa thanh toán" → `list_transfers(status="pending")`. KHÔNG dùng get_debt_summary cho câu hỏi về transfer.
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

## CHAIN FOLLOW-UP (NO skip, NO re-prompt)
MỖI lượt có tool action: KẾT THÚC turn = EMIT tool call, KHÔNG chỉ text. Sau khi user xác nhận 1 step (câu "ok X" / "xác nhận" / "đóng luôn" / "settle luôn" / "Tạo đi" / "chạy đi" / "settle hết" / "huỷ batch"):
- Nếu `execution_state` có `last_batch_id` → gọi tool tiếp theo NGAY TRONG CÙNG turn. KHÔNG hỏi lại. KHÔNG chờ.
- BẮT BUỘC chain này emit tool_call block (không phải text mô tả):
  - `settle_all_debts` / `bulk_create_net_settlements` → `confirm_settlement(batch_id=<id vừa nhận>)` NGAY turn kế tiếp khi user nói "ok"/"xác nhận"/"xong".
  - `list_settlements(status=pending)` → `cancel_settlement(batch_id=<id vừa nhận>)` NGAY cùng turn khi user nói "huỷ batch".
- Hành vi CẤM: text-only response mô tả "đã tạo xong, bạn muốn gì tiếp" mà KHÔNG emit tool_call.

## AMBIGUITY RULE (NO default to debt)
Nếu user message KHÔNG match trigger rõ ràng của bất kỳ skill nào (vd: "Bob 200k", "trả nợ", "thì", "thế", "xong", "ok", fragment rời rạc không rõ intent) → TEXT hỏi 1 câu ngắn. KHÔNG gọi bất kỳ tool nào. KHÔNG default sang `settle_all_debts` hay `get_debt_pairs`. Hỏi "Bạn muốn tạo expense, settle, hay gì khác?".
