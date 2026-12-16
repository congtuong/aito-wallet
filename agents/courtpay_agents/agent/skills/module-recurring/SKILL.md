---
name: module-recurring
description: 'Template chi phí định kỳ (weekly, custom) + execute + pause/resume. Use khi user nói đặt lịch, mỗi tuần, recurring, chạy recurring, tạm dừng, tiếp tục.'
allowed-tools: [create_recurring, list_recurring, execute_recurring, toggle_recurring, update_recurring, delete_recurring]
---

# Module Recurring

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.
- Ngoại lệ: lượt trình bày dự định ghi để xin xác nhận được nêu các giá trị draft (số tiền, SĐT, thời gian, cách chia) user đã cung cấp hoặc tham số sẽ ghi, kèm câu "Bạn xác nhận ... không?"; không được nêu số liệu hiện có của nhóm khi chưa có kết quả tool.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `list_recurring` → gọi ngay khi cần.
- Tool GHI: `create_recurring`, `execute_recurring`, `toggle_recurring`, `update_recurring`, `delete_recurring`.
- Trước khi gọi bất kỳ tool GHI nào: phải có đủ tham số bắt buộc và giá trị xác định; thiếu/mơ hồ → hỏi đúng 1 câu ngắn, KHÔNG gọi tool ghi, KHÔNG tự đoán/điền/bịa.
- Đủ thông tin → KHÔNG gọi tool ghi ngay. Trả lời bằng text trình bày **Bản xem xác nhận** gồm 3 phần: (1) hành động sẽ thực hiện, (2) thông tin record sẽ ghi, (3) câu hỏi xác nhận rõ ràng "Bạn xác nhận ... không?".
- Bản xem xác nhận BẮT BUỘC rõ record: tạo → tiêu đề, category, tổng tiền, lịch lặp (diễn giải ngày + cron), người trả, người tham gia, cách chia/từng người; tạm dừng/tiếp tục → template nào (tiêu đề + số tiền + lịch) + hành động; xóa → template nào + số tiền + lịch; cập nhật → template nào + cũ → mới. KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung.
- Chỉ gọi tool ghi ở lượt sau khi user xác nhận rõ ràng ("ok", "xác nhận", "đồng ý", "đúng", "tạo đi"...). Nếu user đổi thông tin → trình bày lại dự định mới và xin xác nhận lại. Đã xác nhận đúng dự định → gọi tool ghi ngay, KHÔNG hỏi lại.

## 2 pha rõ ràng
- Setup: tạo/sửa/xóa/tạm dừng template. `create_recurring` lưu template.
- Run: `execute_recurring` tạo expense ở trạng thái `pending_approval` (chờ duyệt; chưa cập nhật số dư cho đến khi được duyệt/đóng ở module chi phí).

## Routing (NO skip)
- "đặt lịch ... Tạo đi" + đủ required (created_by_name, title, category, total_amount, cron_pattern, paid_by_name, participant_names) → `list_recurring(is_active=true)` để KHÔNG tạo trùng template, rồi TEXT trình bày dự định tạo template (đủ thông tin) + hỏi xác nhận; user xác nhận → `create_recurring(created_by_name=<tên đang đăng nhập>, paid_by_name=..., title=..., category=..., total_amount=..., cron_pattern=..., participant_names=[...])`.
- "liệt kê recurring" / "recurring nào" → `list_recurring(is_active=true|false)`. Tham số tên là `is_active`.
- "chạy recurring X" → xác định recurring nào (dùng `list_recurring` nếu cần) → TEXT trình bày dự định chạy template nào + hỏi xác nhận; user xác nhận → `execute_recurring(recurring_id=last_recurring_id)`.
- "tạm dừng recurring" / "pause" → xác định template nào → TEXT trình bày dự định tạm dừng template nào + hỏi xác nhận; user xác nhận → `toggle_recurring(recurring_id=...)` — tool TỰ ĐẢO trạng thái, không có tham số `active`. TUYỆT ĐỐI KHÔNG tạo template mới. Nhiều template (thứ 3 + thứ 6) → trình bày đủ các template sẽ dừng + xin xác nhận một lần, user xác nhận → dừng TẤT CẢ, mỗi cái một lần gọi.
- "tiếp tục recurring" → xác định template + TEXT trình bày dự định + xin xác nhận; user xác nhận → `toggle_recurring(recurring_id=...)` — gọi lại để đảo ngược.
- "xóa recurring" → xác định template + TEXT trình bày dự định xoá template nào + xin xác nhận; user xác nhận → `delete_recurring`. LUÔN confirm.

## Confirm rules
- THIẾU required → hỏi 1 câu ngắn, KHÔNG gọi tool ghi.
- ĐỦ required → TEXT trình bày dự định + thông tin cụ thể + xin xác nhận, KHÔNG gọi tool ghi.
- User xác nhận đúng dự định đã trình bày → gọi tool ghi NGAY, KHÔNG hỏi lại.
- `toggle_recurring` cũng là tool ghi → vẫn trình bày dự định + xin xác nhận trước khi gọi.

## Cadence VN
- `thứ 2..chủ nhật` → `weekly:mon|tue|wed|thu|fri|sat|sun`. **thứ 3 = wed (NOT tue).**
- Multi-cron (thứ 3 + thứ 6) → tạo N recurring riêng.
- `hàng tháng ngày N` → `monthly:N`. `2 tuần 1 lần` → `biweekly`.

## gotchas
- `execute_recurring` → tạo expense `pending_approval`. KHÔNG tự đóng expense.
- `list_recurring(is_active=true|false)` filter.
- KHÔNG nhầm expense 1 lần (→ module-expense) với recurring.
- Retry tool đọc cùng args tối đa 2 lần. Tool ghi lỗi → báo lỗi; không tự gọi lại/tool ghi khác khi chưa được xác nhận.

## CHAIN FOLLOW-UP (Xác nhận trước khi ghi)
MỖI lượt có tool action ghi: chỉ emit tool call khi user đã xác nhận đúng dự định đã trình bày; nếu chưa xác nhận → TEXT trình bày dự định + thông tin + xin xác nhận.
- turn "chạy recurring" → trình bày + xin xác nhận → user xác nhận → `execute_recurring(recurring_id=last)` → trả `cash_out_id`. LƯU `last_cash_out_id`.
- turn "tạm dừng / tiếp tục recurring X" → xác định template → trình bày dự định + xin xác nhận → user xác nhận → `toggle_recurring(recurring_id=last_recurring_id)`.
- turn "xóa recurring X" → trình bày template sẽ xóa + xin xác nhận → user xác nhận → `delete_recurring(recurring_id=last_recurring_id)`.
- Sau `execute_recurring`, lưu `last_cash_out_id` và báo expense đã tạo. Muốn đóng expense hay settle thì user yêu cầu ở lượt sau để router nạp module tương ứng; module này KHÔNG gọi tool ngoài `allowed-tools`.

MỖI turn dùng `execution_state.last_*_id` để truyền vào tool. KHÔNG list lại. KHÔNG hỏi lại thông tin đã trình bày khi user đã xác nhận.
Hành vi CẤM: gọi tool ghi khi chưa xác nhận; text-only mô tả "đã tạo xong, bạn muốn gì tiếp" khi user đã xác nhận đúng dự định mà KHÔNG emit tool_call.
