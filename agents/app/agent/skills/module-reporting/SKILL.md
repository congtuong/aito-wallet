---
name: module-reporting
description: 'Tổng kết, báo cáo tháng, lịch sử expense, tổng nợ, số dư. Read-only — KHÔNG mutation. Use khi user nói tổng kết, báo cáo, summary, monthly, tháng này chi bao nhiêu.'
allowed-tools: [get_summary, get_monthly_report, list_expenses, get_debt_summary, get_balance]
---

# Module Reporting

## Routing
- "tổng kết" / "tổng quan" / "summary" → `get_summary()` (no params). "tổng quan chi phí tuần này" cũng là `get_summary()` — KHÔNG gọi `list_expenses` thay cho nó.
- "báo cáo tháng X năm YYYY" → `get_monthly_report(month="YYYY-MM")`. **PHẢI truyền month.**
  - "tháng 9 năm 2026" → `month="2026-09"`.
  - "tháng trước" → compute prev month.
- "lịch sử expense" / "list expense" → `list_expenses()` (optional filter: category, status, paid_by_name).
- "tổng nợ" / "còn nợ bao nhiêu" → `get_debt_summary()`.
- "số dư X" → `get_balance(member_id=X)` REQUIRED `member_id`.

## gotchas
- Read-only. KHÔNG gọi close_expense / cancel / delete / create.
- "báo cáo tháng X" → month param format YYYY-MM. Convert "tháng 9" + current year → "2026-09".
- Số VND nguyên + dấu phẩy: 1,200,000 VND.
- Tên member, KHÔNG UUID.
- Nhiều expense → top 5 + tổng + "còn X nữa".
- KHÔNG có export CSV. Trả lời: "Tính năng chưa hỗ trợ".
- Retry cùng tool cùng args tối đa 2 lần.
