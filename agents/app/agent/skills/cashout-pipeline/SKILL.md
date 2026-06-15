---
name: cashout-pipeline
description: Toàn bộ vòng đời khoản chi — từ ảnh/text thành draft, validate, tạo, đóng, sinh transfer; kèm mẫu định kỳ. Dùng khi user muốn ghi nhận chi phí mới.
---

# Cashout Pipeline — Vòng Đời Khoản Chi

Bao gồm 4 sub-workflow trong cùng 1 skill: image intake, record, lifecycle (update/close/cancel/delete), recurring templates.

## Tổng tiền cuối cùng do user — single source of truth (BẮT BUỘC)

**Nguyên tắc**: số tiền user nói cuối cùng ("tổng 500k", "bill 1.2tr") là CHUẨN, không phải tổng line items suy ra từ ảnh/text. Đã bao gồm discount, VAT, phí, mọi điều chỉnh user muốn áp dụng.

**Trước khi gọi `create_expense` hoặc `create_multi_line_expense`**, agent PHẢI tự tính lại:

```text
user_stated_total = ...   # số user nói cuối cùng, đã trừ discount/cộng VAT

Nếu 1 dòng (create_expense):
    → total_amount = user_stated_total
    → KHÔNG được tự thêm/bớt

Nếu nhiều dòng (create_multi_line_expense):
    → line_items_sum = sum(item.quantity * item.unit_price)
    → Nếu line_items_sum != user_stated_total:
        - Có discount/VAT chưa phân bổ? → phân bổ pro-rata vào unit_price,
          TÍNH LẠI line_items_sum cho khớp user_stated_total.
        - Vẫn lệch? → DỪNG, hỏi user: "Tôi tính line items ra X, user nói Y, lệch Z. Số nào đúng?"
    → line_items_sum == user_stated_total MỚI gọi tool.
```

**Ví dụ**:
- User: "booking sân 500k, giảm giá 50k" → user_stated_total = 450k. Nếu ảnh có 1 dòng 500k → agent phải set unit_price=450000 trước khi gọi tool, không gọi với 500k rồi để tool xử lý.
- User: "nước + sân tổng 200k", ảnh có 2 dòng: 120k + 60k (line_items_sum=180k). Lệch 20k → dừng, hỏi user.
- User: "bill 200k, 3 dòng đều nhau" → mỗi dòng unit_price ≈ 66667, đảm bảo sum chính xác 200001 → KHÔNG được, phải làm tròn 1 dòng (66666+66666+66668=200000) hoặc dùng custom_splits.

**KHÔNG ĐƯỢC**:
- Tự thay đổi `user_stated_total` vì "thấy line items khác".
- Gọi tool với line_items_sum lệch rồi để tool xử lý.
- Bỏ qua validate "line items sum khớp" vì "chắc user nhầm".

## User Profile (liên kết với conductor)

Áp dụng `default_paid_by_name` / `default_split_type` / top-3 notes `kind=person` (cosine-ranked) từ profile khi user mơ hồ (xem conductor để biết rule dùng/không dùng).

**Failure awareness**: trước khi gọi `create_expense` / `create_multi_line_expense` / `validate_cash_out`, kiểm tra profile có note `failure` cho tool tương ứng không. Nếu có `error_class` khớp với dấu hiệu user input (vd: missing field, invalid amount) → chủ động validate trước khi gọi. Nếu có `learned_lessons` liên quan → áp dụng.

Counters + notes được tự động ghi bởi reflection hook khi `create_expense` / `create_multi_line_expense` / `validate_cash_out` thành công (payer→person note, category→category note, failure→failure note). Sub-skill KHÔNG gọi tool để ghi profile.

Nếu user nói "như mọi khi" / "như mọi lần" → dùng top-3 notes `kind=person` (sort theo recency-weighted importance) làm gợi ý participants.

## Khi nào dùng

User nói: "tạo khoản chi", "ghi bill", "đặt sân", "đóng expense", "hủy expense", "đặt lịch hàng tuần", "ảnh hóa đơn này".

## Trạng thái khoản chi

```text
open → closed → cancelled
open → deleted
```

Khi `close_expense` chạy, mỗi người tham gia (trừ `paid_by`) nhận 1 transfer. Trạng thái transfer có thể là `pending` / `progressing` / `partially_paid` (trả góp) / `completed` (trả đủ). Sau khi close, nếu user muốn xử lý thanh toán, **bàn giao về conductor** để sang pha công nợ.

## Sub-workflow A — Image intake (khi có ảnh)

### 1. Đọc ảnh thành draft (chưa mutation)
- Trích xuất: tiêu đề, tổng tiền, danh mục, paid_by (nếu đoán được), line items.
- Hóa đơn nhiều dòng: **BẮT BUỘC** trích từng dòng. Không gộp thành 1 tổng rồi chia đều.
- Có `subtotal` / `discount` / VAT / phí → ưu tiên số phải trả cuối cùng.
- Ảnh mờ hoặc mâu thuẫn với caption → nêu rõ, đừng đoán.

### 2. Hỏi làm rõ field bắt buộc
Phải có trước khi tạo: `paid_by_name`, `participant_names` (cho từng line nếu multi-line), `total_amount` hoặc tổng từng dòng, `category`, cách chia từng dòng.

### 3. Validate
`validate_cash_out(...)` trước khi tạo. Nếu `missing_members` không rỗng → bàn giao về conductor (pha 3) để tạo member trước.

### 4. Tạo
- 1 dòng → `create_expense`
- Nhiều dòng → **BẮT BUỘC** `create_multi_line_expense`, mỗi dòng có `participant_names` + `split_type` riêng
- Hóa đơn có discount/VAT cấp hóa đơn: phân bổ pro-rata vào từng dòng

### 5. Sau tạo
- Nhắc user: khoản chi đang `OPEN`, cần `close_expense` để cập nhật số dư
- KHÔNG tự close, hỏi user trước

## Sub-workflow B — Record (khi user miêu tả text, không có ảnh)

Tương tự intake, bỏ bước 1. Hỏi trực tiếp: paid_by, participants, total_amount, category, split.

## Sub-workflow C — Lifecycle (đã có cash_out_id)

### Xem chi tiết
`get_expense_detail(cash_out_id)` → tiêu đề, danh mục, tổng, trạng thái, line items, splits.

### Liệt kê
`list_expenses(status?, category?, title_search?, paid_by_name?)` — các filter kết hợp được.

### Update (chỉ khi `open`)
`update_expense(cash_out_id, title?, category?, notes?)` — KHÔNG đổi line items ở đây.

### Đổi người trả (chỉ khi `open`)
`update_expense_payer(cash_out_id, new_paid_by_name)`.

### Đóng (open → closed, sinh transfer)
`close_expense(cash_out_id)` — **LUÔN xin xác nhận trước** vì thay đổi số dư:
> "Bạn có chắc muốn đóng '[tên]' trị giá [tổng] VND? Sau khi đóng sẽ sinh [N] transfer pending."

Nếu user đã xác nhận ở lượt trước → gọi ngay trong lượt này, không hỏi lại.

### Hủy (closed → cancelled, đảo ngược transfer)
`cancel_expense(cash_out_id)` — chỉ khi `closed`. **Hỏi trước**: phá hủy dữ liệu.

### Xóa (chỉ khi `open`)
`delete_expense(cash_out_id)` — **Hỏi trước**: phá hủy dữ liệu.

## Sub-workflow D — Recurring (mẫu định kỳ)

### Tạo mẫu
`create_recurring(paid_by_name, title, category, total_amount, cron_pattern, split_type, participant_names, line_items?)`

Cron hỗ trợ: `weekly:mon`...`weekly:sun`, `monthly:1`...`monthly:31`.

**LUÔN hỏi xác nhận cron pattern trước khi tạo**.

### Chạy mẫu (tạo cash_out từ template)
`execute_recurring(recurring_id)` → tạo cash_out mới ở `open`. Phải `close_expense` để cập nhật số dư.

### Bật/tạm dừng
`toggle_recurring(recurring_id)` — active ↔ paused.

### Cập nhật mẫu
`update_recurring(recurring_id, title?, total_amount?, cron_pattern?)`.

### Liệt kê / xóa
`list_recurring(is_active?, category?, title_search?)`, `delete_recurring(recurring_id)`.

## Công cụ tóm tắt

| Workflow | Bắt buộc | Tùy chọn |
|---|---|---|
| Image intake | `validate_cash_out`, `create_expense` / `create_multi_line_expense` | `list_members`, `add_member`, `close_expense` |
| Record | `validate_cash_out`, `create_expense` / `create_multi_line_expense` | `list_members`, `add_member`, `close_expense` |
| Lifecycle | `get_expense_detail`, `list_expenses`, `update_expense`, `update_expense_payer`, `close_expense`, `cancel_expense`, `delete_expense` | — |
| Recurring | `list_recurring`, `create_recurring`, `execute_recurring`, `toggle_recurring`, `update_recurring`, `delete_recurring` | — |

## Bàn giao về conductor

Sau khi `close_expense` thành công → set `last_cash_out_id` rồi nhắc user:

> "Khoản chi đã đóng, sinh [N] transfer. Bạn muốn tôi tạo QR tất toán luôn không?"

Nếu user đồng ý → bàn giao về conductor (pha 2) với `last_cash_out_id` mang theo. Sub-skill `debt-settlement-flow` sẽ nhận ra `last_cash_out_id` và gợi ý tất toán luôn các transfer vừa sinh.

## Phong cách phản hồi

- Ngắn. 1-3 bullet sau khi tạo.
- Hỏi 1 câu duy nhất khi thiếu dữ liệu.
- Không tóm tắt lại field đã có.

## Quy tắc cứng

- **KHÔNG tự tạo member** — nếu thiếu, bàn giao conductor (pha 3).
- **KHÔNG tự đóng khoản chi** sau khi tạo — hỏi user, trừ khi user đã xác nhận ở lượt trước.
- **KHÔNG tự chạy recurring** — chỉ khi user yêu cầu rõ.
- **KHÔNG gộp multi-line thành 1 dòng** để chia đều — mỗi dòng phải có dữ liệu riêng.
- **KHÔNG bịa paid_by / participants** — hỏi nếu không rõ.
- **Danh mục hợp lệ**: `booking`, `ministop`, `coaching`, `equipment`, `other`.
- **Ngôn ngữ**: dùng tên tiếng Việt có dấu cho giao tiếp, tên trường tiếng Anh khi gọi tool.
