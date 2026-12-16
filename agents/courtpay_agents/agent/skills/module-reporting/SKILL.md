---
name: module-reporting
description: 'Tổng kết, báo cáo tháng, lịch sử expense, tổng nợ, số dư. Read-only — KHÔNG mutation. Use khi user nói tổng kết, báo cáo, summary, monthly, tháng này chi bao nhiêu.'
allowed-tools: [get_summary, get_monthly_report, list_expenses, get_pairwise_debts, get_open_transfers_by_status, get_balance]
---

# Module Reporting

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.

## Routing
- "tổng kết" / "tổng quan" / "summary" → `get_summary()` (no params). "tổng quan chi phí tuần này" cũng là `get_summary()` — KHÔNG gọi `list_expenses` thay cho nó.
- "báo cáo tháng X năm YYYY" → `get_monthly_report()` — tool KHÔNG nhận tham số, trả về mảng `months` gồm nhiều tháng.
  - Lấy đúng tháng user hỏi trong kết quả và trả lời riêng tháng đó.
- "lịch sử expense" / "list expense" → `list_expenses()` (optional filter: category, status, paid_by_name).
- "tổng nợ" / "còn nợ bao nhiêu" → `get_pairwise_debts()`, trả `total_amount` (nợ ròng). "Còn bao nhiêu transfer chưa xác nhận" → `get_open_transfers_by_status()`, trả `total_open` (tổng theo transfer — KHÁC số nợ ròng; nói rõ).
- "số dư của mình" (không nêu tên) → `get_balance()` không tham số; KHÔNG tra danh sách thành viên để tìm tên mình. "số dư X" → `get_balance(name=X)`.

## gotchas
- Read-only. KHÔNG gọi bất kỳ tool ghi nào (tạo/đóng/hủy/xóa/sửa/settle).
- "báo cáo tháng X" → tool trả về nhiều tháng: chọn tháng user hỏi (tháng 9 năm 2026 → "2026-09") trong kết quả `months`.
- Số VND nguyên + dấu phẩy: 1,200,000 VND.
- Tên member, KHÔNG UUID.
- Nhiều expense: mặc định top 5 + tổng + "còn X nữa". Nếu user xin "tất cả" hoặc một số lượng cụ thể, trả đúng số đó/đủ danh sách, KHÔNG cắt thêm.
- KHÔNG có export CSV. Trả lời: "Tính năng chưa hỗ trợ".
- Retry cùng tool cùng args tối đa 2 lần.
