---
name: expense-recording
description: Kiểm tra và ghi nhận khoản chi chung, bao gồm hóa đơn nhiều dòng và cách chia chi tiết theo từng dòng.
---

# Skill Ghi Nhận Khoản Chi

Dùng skill này cho mọi khoản chi chung mới của nhóm.

## Ví dụ kích hoạt
- "Tạo khoản chi sân hôm nay"
- "Chia tiền cầu lông cho Alice, Bob, Charlie"
- "Ghi khoản chi 200k do Alice trả"

## Công cụ bắt buộc
- `validate_cash_out`
- `create_expense`
- `create_multi_line_expense`
- `update_session_state`

## Công cụ tùy chọn
- `list_members`
- `add_member`
- `close_expense`

## Luồng bắt buộc

### 1) Thu thập dữ liệu tối thiểu
Xác nhận hoặc thu thập:
- `paid_by_name`
- `participant_names`
- `total_amount` hoặc tổng tiền từng dòng rõ ràng
- `category`
- cách chia nếu không hiển nhiên

Nếu tên chưa rõ hoặc có thể chưa tồn tại, kiểm tra danh sách thành viên trước.

### 2) Kiểm tra trước khi ghi dữ liệu
Dùng `validate_cash_out` trước khi tạo nếu khoản chi phức tạp, có nhiều người tham gia, hoặc còn mơ hồ.

```python
validate_cash_out(
    created_by_name="Alice",
    paid_by_name="Alice",
    category="booking",
    total_amount=200000,
    split_type="equal",
    participant_names=["Alice", "Bob", "Charlie"],
    title="Court booking Saturday",
    notes="optional notes"
)
```

Chỉ tiếp tục khi `ok == true`.
Nếu `missing_members` không rỗng, tạm dừng và chuyển sang flow xác nhận thành viên.

### 3) Tạo khoản chi
- Khoản chi đơn giản hoặc một dòng: `create_expense`
- Nhiều dòng có người tham gia khác nhau hoặc cách chia khác nhau: `create_multi_line_expense`

```python
create_expense(
    created_by_name="Alice",
    paid_by_name="Alice",
    title="Court booking Saturday",
    category="booking",
    total_amount=200000,
    split_type="equal",
    participant_names=["Alice", "Bob", "Charlie"]
)
```

```python
create_multi_line_expense(
    created_by_name="Alice",
    paid_by_name="Alice",
    line_items=[
        {
            "description": "Court fee",
            "unit_price": 200000,
            "quantity": 1,
            "participant_names": ["Alice", "Bob", "Charlie"],
            "split_type": "equal"
        },
        {
            "description": "Shuttlecocks",
            "unit_price": 50000,
            "quantity": 2,
            "participant_names": ["Alice", "Bob"],
            "split_type": "custom",
            "custom_splits": {"Alice": 30000, "Bob": 70000}
        }
    ],
    split_type="equal",
    participant_names=["Alice", "Bob", "Charlie"],
    category="booking"
)
```

Luôn đọc envelope trả về và xác nhận `success` trước khi đi tiếp.

## Quy tắc mutation
- Không tạo khi dữ liệu bắt buộc còn thiếu hoặc chưa rõ.
- Không tự tạo thành viên mới. Phải hỏi trước.
- Người trả phải nằm trong danh sách người tham gia.
- Với `custom`, tổng số tiền chia phải bằng tổng khoản chi.
- Với `percentage`, tổng tỷ lệ phải bằng 100.

## Bước tiếp theo sau khi thành công
- Sau khi tạo, nhắc người dùng khoản chi đang ở trạng thái `OPEN`.
- Hỏi người dùng muốn xem lại hay đóng khoản chi.
- Không gọi `close_expense` trong cùng lượt trừ khi người dùng xác nhận rõ ràng sau khi đã biết kết quả tạo.

## Phong cách phản hồi
- Giữ câu hỏi thu thập dữ liệu ngắn và trực tiếp.
- Giữ giọng điệu cẩn thận.
- Không tóm tắt dài sau khi tạo.

## Quy tắc an toàn
- Dùng tên thành viên. Không hiển thị UUID cho người dùng.
- Danh mục hợp lệ: `booking`, `ministop`, `coaching`, `equipment`, `other`.
- Lưu bản nháp trong `execution_state` khi cần tạo thành viên hoặc chờ xác nhận qua nhiều lượt.
- Nhắc người dùng rằng `close_expense` là bước tách biệt với create và sẽ làm thay đổi công nợ.

## Hướng xử lý dự phòng
- Nếu không có skill chuyên biệt, vẫn thu thập dữ liệu tối thiểu, kiểm tra sớm, rồi chỉ tạo khi không còn mơ hồ.
- Nếu thiếu tool bắt buộc, dừng ở bước làm rõ và nói ngắn gọn capability còn thiếu.

## Khôi phục khi lỗi
- Nếu `validate_cash_out` báo thiếu thành viên, chuyển sang `list_members` hoặc skill `member-discovery` trước khi báo thất bại.
- Nếu tạo khoản chi bị lỗi ràng buộc, kiểm tra lại dữ liệu đầu vào và thử lại 1 lần với tham số đã sửa.
- Không tự bịa dữ liệu khi thiếu; chỉ hỏi người dùng sau khi đã thử tra cứu.
