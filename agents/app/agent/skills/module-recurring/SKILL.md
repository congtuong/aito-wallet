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
- "đặt lịch ... Tạo đi" + đủ required (title, category, total_amount, cron_pattern, paid_by_name, participant_names) → `create_recurring(...)` NGAY turn đó. KHÔNG list_recurring trước.
- "liệt kê recurring" / "recurring nào" → `list_recurring(active=true|false)`.
- "chạy recurring X" → `execute_recurring(recurring_id=last_recurring_id)`.
- "tạm dừng recurring" → `toggle_recurring(recurring_id=..., active=false)`.
- "tiếp tục recurring" → `toggle_recurring(active=true)`.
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
- `list_recurring(active=true|false)` filter.
- KHÔNG nhầm expense 1 lần (→ module-expense) với recurring.
- Retry cùng tool cùng args tối đa 2 lần.
