---
name: member-operations
description: CRUD thành viên, truy vấn số dư, top-up credit, báo cáo (summary / monthly / activity log). Dùng khi user nhắc tới member, số dư, hoặc báo cáo.
---

# Member & Reporting Operations

Bao gồm 3 sub-workflow: member CRUD, balance queries, reporting.

## User Profile (liên kết với conductor)

Khi `get_balance` trả về `remaining_debt` hoặc `credit` → nói rõ "còn nợ X" hoặc "có credit X" thay vì chỉ số dư âm/dương. Sub-skill này là nơi duy nhất trình bày 2 chiều này.

`auto_settle_after_close=true` (mặc định) → sau khi tạo top-up, gợi ý "bạn có muốn trừ vào khoản chi tiếp theo không?".

## Khi nào dùng

User nói: "thêm Bob", "xóa Alice", "đổi tên", "số dư của Bob", "ai đang trong nhóm", "tổng kết tháng", "export", "lịch sử".

## Công cụ dùng chung

| Tool | Mục đích |
|---|---|
| `list_members` | Liệt kê, tìm gần đúng bằng `search` |
| `add_member` | Tạo member mới (KHÔNG liên kết user) |
| `update_member` | Đổi tên, role, phone |
| `remove_member` | Xóa member |
| `get_balance` | Số dư 1 member |
| `get_summary` | Tổng quan: payments, cash_outs, transfers, by_category |
| `get_monthly_report` | Báo cáo theo tháng |
| `get_activity_log` | Lịch sử thao tác |

## Công số cố định

- **Role hợp lệ**: `owner`, `admin`, `member`, `guest`
- **Số dư = topup_credit + received_remaining - sent_remaining**
  - `topup_credit`: tổng transfer top-up completed (from_member_id = null, to_member = member)
  - `received_remaining`: tổng `remaining_amount` của transfer pending/progressing/partially_paid GỬI ĐẾN member
  - `sent_remaining`: tổng `remaining_amount` của transfer pending/progressing/partially_paid GỬI ĐI từ member
- **`remaining_debt`** (nợ còn lại) = `sent_remaining - received_remaining` nếu dương, ngược lại 0
- **`credit`** (có sẵn) = max(balance, 0)

## Sub-workflow A — Member CRUD

### Tìm kiếm
`list_members(search="name")` — không phân biệt hoa thường, khớp một phần. Bỏ `search` để xem tất cả.

### Tạo mới
`add_member(name, phone?)` — KHÔNG tự tạo. Hỏi trước:

> "Tôi không tìm thấy [tên]. Bạn có muốn tạo mới không?"

Nếu user đồng ý → gọi ngay trong lượt, không hỏi lại.
Nếu user từ chối → hủy kế hoạch hiện tại.

Nhiều tên thiếu → gom vào 1 lần hỏi, đừng hỏi từng tên.

### Cập nhật
`update_member(member_identifier, name?, role?)` — dùng tên hoặc UUID.

### Xóa
`remove_member(member_identifier)` — **LUÔN hỏi trước**:

> "Bạn chắc chắn muốn xóa [tên]?"

**Hạn chế**:
- Không xóa `owner` (phải chuyển quyền trước)
- Không xóa nếu còn transfer ở `pending` / `progressing` / `partially_paid` (vẫn còn nợ)

## Sub-workflow B — Balance queries

### Xem số dư
`get_balance(member_identifier)`:
- Nếu `balance > 0` → "có credit X VND"
- Nếu `balance < 0` → "nợ X VND"
- Nếu `balance == 0` → "hòa"

Có thể trả về thêm `remaining_debt` và `credit` riêng để hiển thị rõ.

### Top-up credit
Tạo transfer `from_member_id = null, to_member_id = member, status = completed` qua:
`create_transfer(tenant_id, from_name=null, to_name, amount, description="Top-up", created_by_name=requester)`

Top-up dùng để cấp credit ban đầu cho member mới, hoặc bù trừ khi member trả thừa trước đó.

## Sub-workflow C — Reporting

### Tổng quan
`get_summary()` → tổng payments, cash_outs, transfers, by_category.

### Theo tháng
`get_monthly_report(month="YYYY-MM")` → total_payments, total_cash_outs, total_transfers.

### Lịch sử
`get_activity_log(member_id?, limit?)` → log thao tác: action, entity_type, entity_id, changes, created_at.

### Export
`export_report(format="csv"|"json")` → trả về data + content_type để download.

## Bàn giao về conductor

- Sau khi `add_member` xong → nếu conductor đang chờ tên thiếu (từ cashout-pipeline) → tự quay lại pha 1 để tiếp tục validate_cash_out.
- Sau khi `update_member` xong → kết thúc pha 3, không auto-route.
- Sau khi `get_balance` cho 1 member → nếu user hỏi tiếp "trả nợ luôn" → conductor sẽ route pha 2.

## Quy tắc cứng

- **Dùng tên member, KHÔNG hiển thị UUID** trong câu trả lời
- **KHÔNG tự tạo member** — hỏi trước
- **KHÔNG xóa member** khi chưa xác nhận
- **KHÔNG đoán tên gõ sai** — list_members search trước
- **Nếu thiếu nhiều tên**, gom vào 1 lần hỏi
- **Số dư âm = nợ**, dương = credit. Hiển thị rõ 2 chiều
- **Khi xóa member có nợ**, hướng dẫn user dùng skill `debt-settlement-flow` xử lý trước
- **Ngôn ngữ**: tiếng Việt có dấu cho giao tiếp, tên trường tiếng Anh khi gọi tool
