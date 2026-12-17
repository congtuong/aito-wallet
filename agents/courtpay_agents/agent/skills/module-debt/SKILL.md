---
name: module-debt
description: 'Khám phá nợ, settle batch, QR đơn, xác nhận, partial, payment review. Use khi user nói nợ, trả, QR, tất toán, xác nhận, duyệt, chuyển khoản.'
allowed-tools: [get_my_debts_by_creditor, get_pairwise_debts, get_open_transfers_by_status, list_transfers, list_settlements, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, reject_payment_review, bulk_create_net_settlements, create_transfer, update_transfer, delete_transfer]
---

# Module Debt

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.
- Ngoại lệ: lượt trình bày dự định ghi để xin xác nhận được nêu các giá trị draft (số tiền, SĐT, thời gian, cách chia) user đã cung cấp hoặc tham số sẽ ghi, kèm câu "Bạn xác nhận ... không?"; không được nêu số liệu hiện có của nhóm khi chưa có kết quả tool.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `get_my_debts_by_creditor`, `get_pairwise_debts`, `get_open_transfers_by_status`, `list_transfers`, `list_settlements`, `get_balance`, `generate_bank_transfer_qr` → gọi ngay khi cần.
- Tool GHI: `settle_all_debts`, `bulk_create_net_settlements`, `confirm_settlement`, `cancel_settlement`, `request_payment_review`, `approve_payment_review`, `reject_payment_review`, `create_transfer`, `update_transfer`, `delete_transfer`.
- Trước khi gọi bất kỳ tool GHI nào: phải có đủ tham số bắt buộc và giá trị xác định; thiếu/mơ hồ → hỏi đúng 1 câu ngắn, KHÔNG gọi tool ghi, KHÔNG tự đoán/điền/bịa.
- Đủ thông tin → KHÔNG gọi tool ghi ngay. Trả lời bằng text trình bày **Bản xem xác nhận** gồm 3 phần: (1) hành động sẽ thực hiện, (2) thông tin record sẽ ghi, (3) câu hỏi xác nhận rõ ràng "Bạn xác nhận ... không?".
- Bản xem xác nhận BẮT BUỘC rõ record: người nhận/chủ nợ; số tiền từng người và tổng; khoản nào (transfer/payment: người trả, người nhận, số tiền, trạng thái; batch: gồm những ai, số khoản, số tiền); hành động cụ thể (tạo QR, settle, tạo batch, xác nhận batch, hủy batch, ghi nhận đã chuyển, duyệt/từ chối). KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung; KHÔNG in UUID/raw payload.
- Chỉ gọi tool ghi ở lượt sau khi user xác nhận rõ ràng ("ok", "xác nhận", "đồng ý", "đúng", "đã chuyển"...). Nếu user đổi thông tin → trình bày lại dự định mới và xin xác nhận lại. Đã xác nhận đúng dự định → gọi tool ghi ngay, KHÔNG hỏi lại.

## Routing (CRITICAL — đọc kỹ trước khi gọi tool)
- "tôi đang nợ ai bao nhiêu" → `get_my_debts_by_creditor()` (chỉ khoản MÌNH nợ, theo chủ nợ).
- "ai nợ tôi" / "ai nợ ai" / "ai còn nợ tiền" / "còn ai nợ" → `get_pairwise_debts()` (nợ ròng từng cặp; lọc `pairs` có `to_member_id` = mình để trả lời "ai nợ tôi"). `list_transfers` KHÔNG trả lời được câu hỏi này: nó liệt kê trạng thái từng transfer, không phải ai nợ ai.
- "tạo QR cho X" / "gửi QR cho X" / "QR chuyển khoản cho X" / "settle với X" (X là MỘT người) → gọi `get_my_debts_by_creditor()` trước để xem X có nợ không.
  - Có nợ với X → TEXT trình bày dự định tạo batch settle cho X (số tiền/nợ với X) + hỏi xác nhận; user xác nhận → `settle_all_debts(to_member_identifier=X)`. Trả về MỘT batch + MỘT QR. KHÔNG hỏi số tiền khi nợ đã có.
  - Không có nợ với X → hỏi đúng 1 câu "Bạn muốn chuyển bao nhiêu cho X?".
  - ĐÂY LÀ ĐƯỜNG DUY NHẤT cho QR theo tên người.
- "tất toán tất cả" / "gom hết nợ" / "settle hết" (KHÔNG nêu tên ai) → đọc `get_pairwise_debts()`, lọc `pairs` có `from_member_name` = tên người đang đăng nhập (nợ ròng từng cặp, đã bù trừ hai chiều), rồi TEXT trình bày dự định `bulk_create_net_settlements(scope="self")` (mỗi cặp nợ một batch/QR, kèm `net_amount` từ `pairs`) + hỏi xác nhận; user xác nhận → `bulk_create_net_settlements(scope="self")`. KHÔNG dùng số gross của `get_my_debts_by_creditor()` để trình bày bulk.
- "xác nhận batch" / "ok xác nhận" / "xong" → nếu lượt trước đã trình bày batch cụ thể + thông tin và hỏi xác nhận → `confirm_settlement(batch_id=last_batch_id)` NGAY. Nếu chưa trình bày → TEXT trình bày batch + thông tin + hỏi xác nhận trước, KHÔNG gọi tool.
- "huỷ batch" / "cancel settlement" → TEXT trình bày dự định huỷ batch nào + xin xác nhận; user xác nhận → `cancel_settlement(batch_id=last_batch_id)`.
- "có bao nhiêu transfer pending" / "chuyển khoản nào chờ thanh toán" / "transfer chưa thanh toán" → `list_transfers(status="pending")`.
- "đã chuyển rồi" / "tôi gửi rồi" → TEXT trình bày dự định ghi nhận đã chuyển cho payment/transfer nào + xin xác nhận; user xác nhận → `request_payment_review(payment_id=last_transfer_id)`.
- "ok nhận rồi" / "duyệt" → TEXT trình bày dự định duyệt payment nào + xin xác nhận; user xác nhận → `approve_payment_review(payment_id=last_transfer_id)`.
- "từ chối" / "chưa nhận" → TEXT trình bày dự định từ chối payment nào + xin xác nhận; user xác nhận → `reject_payment_review(payment_id=last_transfer_id)`.
- "transfer pending" / "transfer nào partially_paid" → `list_transfers(status=...)`.
- "tổng nợ" / "còn nợ bao nhiêu" → `get_pairwise_debts()` và trả `total_amount` (nợ ròng pairwise, đã đối trừ hai chiều trong từng cặp). Nếu hỏi "bao nhiêu transfer chưa xác nhận/đã trả một phần" → `get_open_transfers_by_status()` (tổng theo từng transfer, KHÁC số pairwise net — nói rõ đang trả lời câu nào).
- "tạo khoản nợ / ghi nợ giữa hai người" (đủ người nợ, người nhận, số tiền, mô tả nếu có) → TEXT trình bày dự định `create_transfer` (người nợ, người nhận, số tiền, mô tả) + xin xác nhận; user xác nhận → `create_transfer(...)`. Thiếu người nhận/số tiền → hỏi đúng 1 câu.
- "duyệt / từ chối khoản nợ chờ" → xác định transfer (`list_transfers(status="pending")` nếu chưa có id) → TEXT trình bày dự định cập nhật transfer nào (người nợ, người nhận, số tiền, trạng thái mới) + xin xác nhận; user xác nhận → `update_transfer(...)`.
- "sửa / xóa transfer" → xác định transfer (`list_transfers` nếu chưa có id) → TEXT trình bày dự định sửa/xóa (transfer nào, thay đổi cụ thể) + xin xác nhận; user xác nhận → `update_transfer(...)` / `delete_transfer(...)`.
- Bản xem xác nhận cho `create_transfer` / `update_transfer` / `delete_transfer`: người trả, người nhận, số tiền, mô tả, trạng thái hiện tại → mới; câu "Bạn xác nhận ... không?".

## Danh sách nợ (BẮT BUỘC)
- Hỏi "ai nợ ai" / "ai nợ tôi" / "còn ai nợ": hiển thị đủ các cặp có trong kết quả tool, không cắt bớt người nợ.
- Nếu danh sách quá dài, nêu tổng số cặp + các cặp chính và nói rõ còn bao nhiêu cặp chưa hiển thị; KHÔNG im lặng bỏ người.
- User xin "tất cả" hoặc số lượng cụ thể → trả đúng yêu cầu, không áp giới hạn mặc định.

## QUY TẮC QR (BẮT BUỘC)
- **Mỗi người được nêu = MỘT QR.** Một người → trình bày dự định `settle_all_debts(X)` + xin xác nhận, user xác nhận → gọi. Hai người X và Y → trình bày dự định chung cho cả X và Y (số tiền từng người) + xin xác nhận một lần, user xác nhận → gọi `settle_all_debts(X)` rồi `settle_all_debts(Y)` (2 QR). KHÔNG tạo QR cho người không được nêu.
- **"Settle 2 người" không nêu tên** → `get_my_debts_by_creditor()`: nếu đúng 2 người có nợ → trình bày dự định + xin xác nhận rồi `settle_all_debts` cho từng người; nếu nhiều hơn 2 → hỏi chọn đúng 2 người.
- "Settle tất cả" / "hết nợ" → đọc `get_pairwise_debts()` (lọc `from_member_name` = người đang đăng nhập), trình bày dự định `bulk_create_net_settlements(scope="self")` kèm số `net_amount` từng cặp + xin xác nhận; user xác nhận → gọi — một batch mỗi cặp nợ, UI hiển thị một QR cho mỗi batch.
- **LUÔN xin xác nhận trước khi gọi tool ghi settle/QR.** Không hỏi lại thông tin đã rõ (số tiền, chọn toàn bộ hay một phần); chỉ trình bày dự định ghi + thông tin cụ thể + hỏi xác nhận một lần.
- **QR theo tên = tất toán TOÀN BỘ nợ hiện tại với người đó.** "Gửi QR cho X" KHÔNG mơ hồ: mặc định trình bày dự định `settle_all_debts(to_member_identifier=X)` cho toàn bộ nợ; user xác nhận mới gọi. KHÔNG hỏi "toàn bộ hay một phần", KHÔNG hỏi số tiền khi đã có nợ.
- `generate_bank_transfer_qr(transfer_id)` CHỈ dùng khi user chỉ đích danh MỘT transfer đã có (vd "QR của khoản chuyển khoản này", "QR transfer <id>") — một lần gọi duy nhất.
- TUYỆT ĐỐI không dùng `bulk_create_net_settlements(scope="tenant")` khi user chỉ hỏi QR cho một người; nó tạo batch cho toàn bộ nhóm.
- Nếu user không nêu tên và có nhiều người: hỏi đúng 1 câu "Bạn muốn QR cho ai?" — KHÔNG tự chọn và KHÔNG tạo nhiều QR.

## Chain confirm_settlement
1. `bulk_create_net_settlements` hoặc `settle_all_debts` → trả `batch_id` + `qr_payload`. LƯU `last_batch_id`. Trình bày kết quả batch/QR + thông tin batch và hỏi xác nhận trước khi gọi `confirm_settlement`.
2. User nói "xác nhận" / "ok" / "xong" sau khi đã được trình bày batch → `confirm_settlement(batch_id=last_batch_id)` NGAY.

## Chain QR theo người
1. Trình bày dự định settle cho X + xin xác nhận → user xác nhận → `settle_all_debts(to_member_identifier=X)` → MỘT batch + MỘT QR.
2. LƯU `last_batch_id`. Trình bày batch + hỏi xác nhận trước khi `confirm_settlement`.
3. Payer nói "đã chuyển" sau khi đã được trình bày batch → KHÔNG gọi `confirm_settlement` thay creditor (chỉ creditor/admin được xác nhận); cho biết creditor/admin cần xác nhận batch. Khi creditor/admin nói "đã nhận" / "ok xác nhận" → trình bày batch + xin xác nhận → `confirm_settlement(batch_id=last_batch_id)`.
4. KHÔNG gọi thêm `generate_bank_transfer_qr` sau `settle_all_debts`.

## Chain QR cho một transfer cụ thể
1. User chỉ đích danh transfer → `generate_bank_transfer_qr(transfer_id)`.
2. LƯU `last_transfer_id`.
3. Payer nói "đã chuyển" → trình bày dự định ghi nhận chuyển khoản + xin xác nhận; user xác nhận → `request_payment_review(payment_id=last_transfer_id)`.
4. Receiver nói "ok nhận rồi" → trình bày dự định duyệt + xin xác nhận; user xác nhận → `approve_payment_review(payment_id=last_transfer_id)`.

## gotchas
- `bulk_create_net_settlements` = một batch mỗi cặp nợ ròng (mỗi batch có QR). `settle_all_debts` = một batch + một QR cho một người.
- `get_balance()` (không tham số) = số dư của mình; `get_balance(name=X)` = của X. `balance>0` = credit, `<0` = nợ, `0` = hòa. Tên thật luôn được ưu tiên hơn alias ("me", "tôi", "mình"); KHÔNG dùng "minh" làm alias.
- KHÔNG hiển thị raw EMV `qr_payload`. KHÔNG duyệt khi chưa có "đã chuyển".
- `not_linked` (bank config thiếu) → DỪNG.
- Retry tool đọc cùng args tối đa 2 lần. Tool ghi lỗi → báo lỗi; không tự gọi lại/tool ghi khác khi chưa được xác nhận.

## CHAIN FOLLOW-UP (Xác nhận trước khi ghi)
- User đã xác nhận đúng dự định đã trình bày → KẾT THÚC turn = EMIT tool call ghi, KHÔNG chỉ text.
- Chưa có xác nhận (kể cả user vừa nêu đủ thông tin) → TEXT trình bày dự định + thông tin + xin xác nhận, KHÔNG gọi tool ghi.
- Sau khi tool ghi trả kết quả (vd batch_id, payment_id) → trình bày kết quả + dự định của bước ghi tiếp theo + xin xác nhận; user xác nhận mới gọi bước tiếp theo.
- BẮT BUỘC chain khi đã có xác nhận (không phải text mô tả):
  - `settle_all_debts` / `bulk_create_net_settlements` → user (creditor/admin) xác nhận batch đã trình bày → `confirm_settlement(batch_id=<id vừa nhận>)` NGAY turn kế tiếp; payer không tự gọi `confirm_settlement`.
  - `list_settlements(status=pending)` → user xác nhận huỷ batch đã trình bày → `cancel_settlement(batch_id=<id vừa nhận>)` NGAY.
- Hành vi CẤM: gọi tool ghi khi chưa xác nhận; text-only mô tả "đã tạo xong, bạn muốn gì tiếp" khi user đã xác nhận đúng dự định mà KHÔNG emit tool_call.

## AMBIGUITY RULE (NO default to debt)
Nếu user message KHÔNG match trigger rõ ràng của bất kỳ skill nào (vd: "Bob 200k", "trả nợ", "thì", "thế", "xong", "ok", fragment rời rạc không rõ intent) → TEXT hỏi 1 câu ngắn. KHÔNG gọi bất kỳ tool nào. KHÔNG default sang `settle_all_debts` hay `get_my_debts_by_creditor`. Hỏi "Bạn muốn tạo expense, settle, hay gì khác?".
