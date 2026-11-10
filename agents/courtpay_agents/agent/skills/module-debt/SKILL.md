---
name: module-debt
description: 'Khám phá nợ, settle batch, QR đơn, xác nhận, partial, payment review. Use khi user nói nợ, trả, QR, tất toán, xác nhận, duyệt, chuyển khoản.'
allowed-tools: [get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, list_settlements, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, reject_payment_review, bulk_create_net_settlements]
---

# Module Debt

## Routing (CRITICAL — đọc kỹ trước khi gọi tool)
- "tôi đang nợ ai bao nhiêu" / "ai nợ tôi" → `get_debt_pairs()` hoặc `get_debts()`.
- "tạo QR cho X" / "gửi QR cho X" / "QR chuyển khoản cho X" / "settle với X" (X là MỘT người) → gọi `get_debt_pairs()` trước để xem X có nợ không.
  - Có nợ với X → `settle_all_debts(to_member_identifier=X)` NGAY. Trả về MỘT batch + MỘT QR. KHÔNG hỏi số tiền khi nợ đã có.
  - Không có nợ với X → hỏi đúng 1 câu "Bạn muốn chuyển bao nhiêu cho X?".
  - ĐÂY LÀ ĐƯỜNG DUY NHẤT cho QR theo tên người.
- "tất toán tất cả" / "gom hết nợ" / "settle hết" (KHÔNG nêu tên ai) → `bulk_create_net_settlements(scope="self")` — mỗi người một batch, mỗi batch có QR riêng.
- "xác nhận batch" / "ok xác nhận" / "xong" → `confirm_settlement(batch_id=last_batch_id)`. NGAY turn, KHÔNG hỏi lại.
- "huỷ batch" / "cancel settlement" → `cancel_settlement(batch_id=last_batch_id)`.
- "có bao nhiêu transfer pending" / "chuyển khoản nào chờ thanh toán" / "transfer chưa thanh toán" → `list_transfers(status="pending")`. KHÔNG dùng get_debt_summary cho câu hỏi về transfer.
- "đã chuyển rồi" / "tôi gửi rồi" → `request_payment_review(payment_id=last_transfer_id)`.
- "ok nhận rồi" / "duyệt" → `approve_payment_review(payment_id=last_transfer_id)`.
- "từ chối" / "chưa nhận" → `reject_payment_review(payment_id=last_transfer_id)`.
- "transfer pending" / "transfer nào partially_paid" → `list_transfers(status=...)`.
- "tổng nợ" / "còn nợ bao nhiêu" → `get_debt_summary()`.

## QUY TẮC QR (BẮT BUỘC)
- **Mỗi người được nêu = MỘT QR.** Một người → `settle_all_debts(X)`. Hai người X và Y → `settle_all_debts(X)` rồi `settle_all_debts(Y)` (2 QR). KHÔNG tạo QR cho người không được nêu.
- **"Settle 2 người" không nêu tên** → `get_debt_pairs()`: nếu đúng 2 người có nợ → `settle_all_debts` cho từng người; nếu nhiều hơn 2 → hỏi chọn đúng 2 người.
- **"Settle tất cả" / "hết nợ"** → `bulk_create_net_settlements(scope="self")` — một batch mỗi người, UI hiển thị một QR cho mỗi người.
- **KHÔNG hỏi xác nhận.** User đã yêu cầu "gửi QR cho X" → gọi `settle_all_debts` NGAY; không hỏi "bạn có xác nhận không", không hỏi "toàn bộ hay một phần".
- **QR theo tên = tất toán TOÀN BỘ nợ hiện tại với người đó.** "Gửi QR cho X" KHÔNG mơ hồ: mặc định `settle_all_debts(to_member_identifier=X)` cho toàn bộ nợ. KHÔNG hỏi "toàn bộ hay một phần", KHÔNG hỏi số tiền khi đã có nợ.
- `generate_bank_transfer_qr(transfer_id)` CHỈ dùng khi user chỉ đích danh MỘT transfer đã có (vd "QR của khoản chuyển khoản này", "QR transfer <id>") — một lần gọi duy nhất.
- TUYỆT ĐỐI không dùng `bulk_create_net_settlements(scope="tenant")` khi user chỉ hỏi QR cho một người; nó tạo batch cho toàn bộ nhóm.
- Nếu user không nêu tên và có nhiều người: hỏi đúng 1 câu "Bạn muốn QR cho ai?" — KHÔNG tự chọn và KHÔNG tạo nhiều QR.

## Chain confirm_settlement
1. `bulk_create_net_settlements` hoặc `settle_all_debts` → trả `batch_id` + `qr_payload`. LƯU `last_batch_id`.
2. User nói "xác nhận" / "ok" / "xong" → `confirm_settlement(batch_id=last_batch_id)` NGAY.

## Chain QR theo người
1. `settle_all_debts(to_member_identifier=X)` → MỘT batch + MỘT QR.
2. LƯU `last_batch_id`.
3. Payer nói "đã chuyển" → `confirm_settlement(batch_id=last_batch_id)` (creditor/admin xác nhận).
4. KHÔNG gọi thêm `generate_bank_transfer_qr` sau `settle_all_debts`.

## Chain QR cho một transfer cụ thể
1. User chỉ đích danh transfer → `generate_bank_transfer_qr(transfer_id)`.
2. LƯU `last_transfer_id`.
3. Payer nói "đã chuyển" → `request_payment_review(payment_id=last_transfer_id)`.
4. Receiver nói "ok nhận rồi" → `approve_payment_review(payment_id=last_transfer_id)`.

## gotchas
- `bulk_create_net_settlements` = một batch mỗi người (mỗi batch có QR). `settle_all_debts` = một batch + một QR cho một người.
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
