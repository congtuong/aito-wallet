---
name: recurring-expenses
description: Tạo và quản lý các mẫu khoản chi định kỳ có thể chạy theo lịch.
---

# Skill Khoản Chi Định Kỳ

Dùng skill này khi người dùng muốn thiết lập các khoản chi lặp lại theo lịch.

## Trường hợp sử dụng
- "Tạo khoản chi định kỳ mỗi thứ 2"
- "Thiết lập lịch thuê sân hàng tuần"
- "Khoản chi lặp lại hàng tháng"
- "Tắt/bật khoản chi định kỳ"
- "Chạy khoản chi định kỳ tuần này"

## Trạng thái khoản chi định kỳ
- **active**: Mẫu đang hoạt động, có thể chạy.
- **paused**: Mẫu đang tạm dừng, không thể chạy cho tới khi bật lại.

## Các flow

### Liệt kê mẫu định kỳ
```python
list_recurring()                                        # tất cả
list_recurring(is_active=true)                          # chỉ mẫu đang active
list_recurring(category="booking")                    # lọc theo danh mục
list_recurring(title_search="court")                  # tìm theo tiêu đề
```

### Tạo mẫu định kỳ
```python
create_recurring(
    created_by_name="Alice",
    paid_by_name="Alice",
    title="Đặt sân hàng tuần",
    category="booking",
    total_amount=200000,
    cron_pattern="weekly:mon",          # mẫu lịch
    split_type="equal",                 # chiến lược chia mặc định
    participant_names=["Alice", "Bob", "Charlie"]
)
```

**Mẫu cron hỗ trợ**:
- `weekly:mon` đến `weekly:sun` — hàng tuần theo thứ cụ thể
- `monthly:1` đến `monthly:31` — hàng tháng theo ngày cụ thể

**Có line items**:
```python
create_recurring(
    ...,
    line_items=[
        {"description": "Tiền sân", "unit_price": 200000, "quantity": 1},
        {"description": "Cầu", "unit_price": 50000, "quantity": 2}
    ]
)
```

### Chạy mẫu (tạo khoản chi từ mẫu)
Việc này tạo một khoản chi MỚI ở trạng thái open từ mẫu định kỳ.
```python
execute_recurring(recurring_id="<UUID>")
```
Lưu ý: Khoản chi được tạo ra vẫn là `OPEN` — phải gọi `close_expense` thì số dư mới cập nhật.

### Bật/Tạm dừng
```python
toggle_recurring(recurring_id="<UUID>")
```
Tạm dừng mẫu đang active hoặc bật lại mẫu đang paused.

### Cập nhật mẫu
```python
update_recurring(
    recurring_id="<UUID>",
    title="Tên mới",                   # tùy chọn
    total_amount=250000,                # tùy chọn
    cron_pattern="weekly:fri"          # tùy chọn
)
```

### Xóa mẫu
```python
delete_recurring(recurring_id="<UUID>")
```

## Phong cách phản hồi
- Giữ xác nhận lịch và lời nhắc thật ngắn.
- Giữ giọng lên kế hoạch rõ ràng, tránh giải thích dài dòng về lịch.

## Luồng xử lý
1. **Luôn xác nhận lịch**: Hỏi người dùng xác nhận cron pattern trước khi tạo.
2. **Giải thích flow execute**: "Khi chạy, tôi sẽ tạo một khoản chi mới dạng OPEN. Bạn cần đóng (close) nó để cập nhật số dư."
3. **Mẫu không phải khoản chi thực**: Recurring template KHÔNG ảnh hưởng số dư. Chỉ `execute_recurring` + `close_expense` mới ảnh hưởng số dư.
