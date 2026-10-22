---
name: module-recurring
description: 'Template chi phí định kỳ (weekly, custom) + execute + pause/resume. Use khi user nói đặt lịch, mỗi tuần, recurring, chạy recurring, tạm dừng, tiếp tục.'
allowed-tools: [create_recurring, list_recurring, execute_recurring, toggle_recurring, update_recurring, delete_recurring]
---

# Module Recurring

## 2 pha rõ ràng
- Setup: tạo/sửa/xóa/tạm dừng template. `create_recurring` lưu template.
- Run: `execute_recurring` mới tạo expense open.

## Routing (NO skip)
- "đặt lịch ... Tạo đi" + đủ required (title, category, total_amount, cron_pattern, paid_by_name, participant_names) → `list_recurring(is_active=true)` để KHÔNG tạo trùng template, rồi `create_recurring(...)` NGAY turn đó nếu chưa có template tương ứng.
- "liệt kê recurring" / "recurring nào" → `list_recurring(is_active=true|false)`. Tham số tên là `is_active`.
- "chạy recurring X" → `execute_recurring(recurring_id=last_recurring_id)`.
- "tạm dừng recurring" / "pause" → `toggle_recurring(recurring_id=...)` — tool TỰ ĐẢO trạng thái, không có tham số `active`. TUYỆT ĐỐI KHÔNG tạo template mới. Nhiều template (thứ 3 + thứ 6) → dừng TẤT CẢ, mỗi cái một lần gọi.
- "tiếp tục recurring" → `toggle_recurring(recurring_id=...)` — gọi lại để đảo ngược.
- "xóa recurring" → `delete_recurring`. LUÔN confirm.

## Confirm rules
- THIẾU required → hỏi 1 câu ngắn.
- ĐỦ + "Tạo đi"/"ok tạo" → `create_recurring` NGAY. KHÔNG hỏi lại.
- `toggle_recurring`: KHÔNG cần confirm.

## Cadence VN
- `thứ 2..chủ nhật` → `weekly:mon|tue|wed|thu|fri|sat|sun`. **thứ 3 = wed (NOT tue).**
- Multi-cron (thứ 3 + thứ 6) → tạo N recurring riêng.
- `hàng tháng ngày N` → `monthly:N`. `2 tuần 1 lần` → `biweekly`.

## gotchas
- `execute_recurring` → tạo expense open. KHÔNG tự `close_expense`.
- `list_recurring(is_active=true|false)` filter.
- KHÔNG nhầm expense 1 lần (→ module-expense) với recurring.
- Retry cùng tool cùng args tối đa 2 lần.

## CHAIN FOLLOW-UP (NO skip, NO re-prompt)
MỖI lượt có tool action: KẾT THÚC turn = EMIT tool call, KHÔNG chỉ text. Khi user yêu cầu full chain (multi-turn, mỗi turn 1 step):
- turn "chạy recurring" → `execute_recurring(recurring_id=last)` → trả `cash_out_id`. LƯU `last_cash_out_id`.
- turn "đóng expense vừa tạo" → `close_expense(cash_out_id=last_cash_out_id)`. KHÔNG list_expenses.
- turn "settle" → `settle_all_debts(...)` hoặc `bulk_create_net_settlements(...)` → trả `batch_id`. LƯU `last_batch_id`.
- turn "xác nhận" → `confirm_settlement(batch_id=last_batch_id)` NGAY. KHÔNG hỏi lại.

MỖI turn dùng `execution_state.last_*_id` để truyền vào tool. KHÔNG list lại. KHÔNG hỏi "bạn muốn gì tiếp" khi plan đã rõ.
Hành vi CẤM: text-only response mô tả "đã tạo xong, bạn muốn gì tiếp" mà KHÔNG emit tool_call.
