---
name: module-expense
description: 'Tạo expense 1 dòng / multi-line / ảnh. close / cancel / delete / reopen / list / update. Use khi user nói tạo expense, đặt sân, bill, ảnh hóa đơn, ghi chi, đóng expense.'
allowed-tools: [validate_cash_out, create_expense, create_multi_line_expense, get_expense_detail, list_expenses, update_expense, update_expense_payer, close_expense, cancel_expense, delete_expense, reopen_expense]
---

# Module Expense

## ID resolution
- `create_expense` / `create_multi_line_expense` nhận **TÊN** (`created_by_name`, `paid_by_name`, `participant_names`, `custom_splits`) → truyền tên thẳng, KHÔNG cần `list_members()`.
- `close_expense` / `update_expense` / `cancel_expense` / `delete_expense` / `reopen_expense` / `get_expense_detail` nhận **UUID** (`cash_out_id`) → gọi `list_expenses()` trước để lấy id, rồi truyền UUID.
- `list_expenses(paid_by_name=X)` nhận name.

`created_by_name` = tên người đang đăng nhập (mục "NGƯỜI ĐANG ĐĂNG NHẬP" trong system prompt). `paid_by_name` = người user nói là đã trả. KHÔNG hỏi user "ai là người tạo" — đã biết.

Thiếu TÊN người tham gia → gọi `list_members()` để lấy danh sách nhóm, KHÔNG hỏi user ngay. Chỉ hỏi khi đã có danh sách mà vẫn không rõ ai tham gia (ví dụ nhóm nhiều người và user chỉ nói "chia đều N người").

## Routing (NO skip)
- "tạo expense X VND, Y trả, chia Z" + đủ info + "Tạo đi"/"ok" → `validate_cash_out(...)` → `create_expense(...)` NGAY turn đó.
- "nhiều món" / "tách dòng" / list nhiều amount + user đã cung cấp split → `create_multi_line_expense(...)` DIRECT. KHÔNG gọi validate_cash_out ở turn tiếp theo.
- "ảnh hóa đơn" / "ảnh này" / "ảnh bill" → `create_expense(...)` DIRECT: total_amount = tổng đọc được TRONG ẢNH, title/category/người trả/người tham gia theo user nói. TUYỆT ĐỐI KHÔNG trả lời bằng lời, KHÔNG hỏi user nhập tay, KHÔNG bảo user tự tạo — hãy gọi tool.
- "đóng expense X" (turn 0, mơ hồ) → `list_expenses(...)` → hỏi "Bạn muốn đóng expense nào?". KHÔNG gọi close.
- CHỈ gọi `close_expense` khi expense có status=open. Expense đã closed/cancelled → KHÔNG gọi close_expense; nói rõ trạng thái và hỏi expense nào cần đóng.
- "đóng luôn" / "ok đóng" (turn 1+) → `close_expense(cash_out_id=last_cash_out_id)`.
- "chi tiết expense" → `get_expense_detail(cash_out_id=...)`.
- "list expense booking tháng này" → `list_expenses(category=booking)`.

## Multi-turn flow
Turn 0 mơ hồ → text hỏi, KHÔNG tool. Turn 1+ user confirm → tool.

## Close / cancel / delete / reopen
- `close_expense`: status=open → closed. Dùng `last_cash_out_id`.
- `cancel_expense`: chỉ admin, status=closed → cancelled.
- `delete_expense`: chỉ status=open.
- `reopen_expense`: closed|cancelled → open.

## gotchas
- `category` enum: `booking | ministop | coaching | equipment | other`.
- `split_type`: `equal | custom | percentage`.
- User-stated total = sum(line_items.quantity * unit_price). Lệch → hỏi.
- Validate lỗi → KHÔNG gọi create.
- Retry cùng tool cùng args tối đa 2 lần.

## CHAIN FOLLOW-UP (NO skip, NO re-prompt)
MỖI lượt có tool action: KẾT THÚC turn = EMIT tool call, KHÔNG chỉ text.
- `create_expense` → `close_expense(cash_out_id=<id vừa nhận>)` NGAY khi user nói "đóng luôn"/"đóng đi". Dùng `execution_state.last_cash_out_id`.
- LƯU `cash_out_id` → `execution_state.last_cash_out_id` sau create_expense / create_multi_line_expense.
- Hành vi CẤM: text-only response mô tả "đã tạo xong, bạn muốn gì tiếp" mà KHÔNG emit tool_call.
