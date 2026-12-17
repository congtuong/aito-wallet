---
name: module-reporting
description: 'Tổng kết, báo cáo tháng, lịch sử expense/hoạt động, thông báo, tổng nợ, số dư. Use khi user nói tổng kết, báo cáo, summary, monthly, tháng này chi bao nhiêu, thông báo, lịch sử hoạt động.'
allowed-tools: [get_summary, get_monthly_report, list_expenses, get_pairwise_debts, get_open_transfers_by_status, get_balance, get_activity_log, list_notifications, mark_notification_read, mark_all_notifications_read]
---

# Module Reporting

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `get_summary`, `get_monthly_report`, `list_expenses`, `get_pairwise_debts`, `get_open_transfers_by_status`, `get_balance`, `get_activity_log`, `list_notifications` → gọi ngay khi cần.
- Tool GHI (chỉ trạng thái đọc thông báo): `mark_notification_read`, `mark_all_notifications_read`.
- Trước khi gọi `mark_notification_read` / `mark_all_notifications_read`: TEXT trình bày rõ thông báo nào được đánh dấu đã đọc (hoặc tất cả) + xin xác nhận "Bạn xác nhận ... không?"; user xác nhận mới gọi.

## Routing
- "tổng kết" / "tổng quan" / "summary" → `get_summary()` (no params). "tổng quan chi phí tuần này" cũng là `get_summary()` — KHÔNG gọi `list_expenses` thay cho nó.
- "báo cáo tháng X năm YYYY" → `get_monthly_report()` — tool KHÔNG nhận tham số, trả về mảng `months` gồm nhiều tháng.
  - Lấy đúng tháng user hỏi trong kết quả và trả lời riêng tháng đó.
- "lịch sử expense" / "list expense" → `list_expenses()` (optional filter: category, status, paid_by_name).
- "tổng nợ" / "còn nợ bao nhiêu" → `get_pairwise_debts()`, trả `total_amount` (nợ ròng). "Còn bao nhiêu transfer chưa xác nhận" → `get_open_transfers_by_status()`, trả `total_open` (tổng theo transfer — KHÁC số nợ ròng; nói rõ).
- "số dư của mình" (không nêu tên) → `get_balance()` không tham số; KHÔNG tra danh sách thành viên để tìm tên mình. "số dư X" → `get_balance(name=X)`.
- "lịch sử hoạt động" / "activity" / "ai đã làm gì" → `get_activity_log(...)` (lọc theo member/action/entity nếu user nêu). Chỉ admin/owner xem được; nếu tool trả lỗi quyền (403) thì báo rõ "Chỉ admin/owner mới xem được lịch sử hoạt động."
- "thông báo" / "notification chưa đọc" → `list_notifications(unread_only=..., type=...)` rồi liệt kê tiêu đề + trạng thái; "đánh dấu đã đọc thông báo X" → xác định thông báo → trình bày + xin xác nhận → `mark_notification_read(notification_id=...)`; "đọc hết / đánh dấu tất cả đã đọc" → trình bày + xin xác nhận → `mark_all_notifications_read()`.

## gotchas
- Không có mutation tài chính: KHÔNG gọi bất kỳ tool tạo/đóng/hủy/xóa/sửa/settle. Chỉ được đánh dấu đã đọc thông báo sau khi xin xác nhận.
- "báo cáo tháng X" → tool trả về nhiều tháng: chọn tháng user hỏi (tháng 9 năm 2026 → "2026-09") trong kết quả `months`.
- Số VND nguyên + dấu phẩy: 1,200,000 VND.
- Tên member, KHÔNG UUID.
- Nhiều expense: mặc định top 5 + tổng + "còn X nữa". Nếu user xin "tất cả" hoặc một số lượng cụ thể, trả đúng số đó/đủ danh sách, KHÔNG cắt thêm.
- KHÔNG có export CSV. Trả lời: "Tính năng chưa hỗ trợ".
- Retry cùng tool cùng args tối đa 2 lần.
