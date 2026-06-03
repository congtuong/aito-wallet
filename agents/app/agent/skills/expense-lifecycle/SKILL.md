---
name: expense-lifecycle
description: Xem, cập nhật, chốt, hủy và xóa các khoản chi đã được tạo.
---

# Skill Quản Lý Vòng Đời Khoản Chi

Dùng skill này khi người dùng muốn quản lý các khoản chi đã được tạo trước đó.

## Trường hợp sử dụng
- "Xem chi tiết khoản chi hôm qua"
- "Sửa tên khoản chi"
- "Đóng khoản chi này đi" (chốt để cập nhật số dư)
- "Hủy khoản chi" (đảo ngược khoản chi đã đóng)
- "Xóa khoản chi" (xóa khoản còn mở)
- "Đổi người trả tiền"

## Trạng thái khoản chi
```text
open → closed → cancelled
open → deleted
```
- **open**: Có thể sửa, đổi người trả, đóng, hoặc xóa. Số dư CHƯA bị ảnh hưởng.
- **closed**: Đã tạo transfer tất toán. Số dư đã cập nhật. Có thể hủy để đảo ngược toàn bộ.
- **cancelled**: Tất cả transfer tất toán đã bị đảo ngược. Trạng thái cuối.

## Các flow

### Xem chi tiết khoản chi
```python
get_expense_detail(cash_out_id="<UUID>")
```
Trả về tiêu đề, danh mục, tổng tiền, trạng thái, line items và phần chia của từng người.

### Liệt kê khoản chi
```python
list_expenses()                                                # tất cả
list_expenses(status="open")                                 # chỉ khoản mở
list_expenses(category="booking")                            # lọc theo danh mục
list_expenses(title_search="sân")                            # tìm theo tiêu đề
list_expenses(paid_by_name="Alice")                          # lọc theo người trả
list_expenses(status="open", category="booking")           # kết hợp bộ lọc
```

### Cập nhật khoản chi đang open (title, category, notes)
```python
update_expense(
    cash_out_id="<UUID>",
    title="Tên mới",                 # tùy chọn
    category="booking",              # tùy chọn: booking | ministop | coaching | equipment | other
    notes="Ghi chú mới"              # tùy chọn
)
```

### Đổi người trả (chỉ khoản open)
```python
update_expense_payer(
    cash_out_id="<UUID>",
    new_paid_by_name="Bob"
)
```

### Đóng khoản chi → tạo transfer tất toán
Đây là bước QUAN TRỌNG làm thay đổi số dư.
```python
close_expense(cash_out_id="<UUID>")
```
Tác động:
- Trạng thái → `closed`
- Tạo transfer `PENDING` từ từng người tham gia tới người trả
- Tính lại số dư cho tất cả thành viên liên quan

### Hủy khoản chi đã đóng → đảo ngược toàn bộ
```python
cancel_expense(cash_out_id="<UUID>")
```
Quy tắc:
- Chỉ hoạt động với khoản chi `CLOSED`
- Hủy TẤT CẢ pending settlement transfer liên quan
- Không thể hủy nếu đã có settlement transfer hoàn tất
- Tính lại số dư

### Xóa khoản chi đang open
```python
delete_expense(cash_out_id="<UUID>")
```
Quy tắc:
- Chỉ hoạt động với khoản chi `OPEN`
- Xóa vĩnh viễn khoản chi

## Phong cách phản hồi
- Giữ xác nhận ngắn, rõ, dứt khoát.
- Giữ giọng quản lý cẩn thận, tránh cảnh báo dài dòng.

## Luồng xử lý
1. **Luôn kiểm tra trạng thái trước**: Gọi `get_expense_detail` hoặc `list_expenses` để hiểu trạng thái hiện tại.
2. **Giải thích tác động và LUÔN XÁC NHẬN trước khi đóng**: Vì việc đóng khoản chi làm thay đổi số dư và tạo pending settlement transfer, bạn **LUÔN PHẢI** xin xác nhận rõ ràng (ví dụ: "Bạn có chắc chắn muốn chốt khoản chi '[Tên]' trị giá [Số tiền] VND này không?") trước khi gọi `close_expense`. Không được tự gọi hoặc gọi im lặng.
   - Nếu lượt hiện tại đã là câu trả lời đồng ý cho xác nhận chốt đang chờ, hãy gọi `close_expense` ngay trong lượt này. Không hỏi lại cùng một xác nhận.
3. **Xác nhận trước hành động phá hủy dữ liệu**: Luôn hỏi trước khi hủy/xóa.
4. **Sau khi đóng**: Hiển thị tóm tắt tất toán và nhắc người dùng dùng skill `debt-settlement` để xử lý thanh toán.

## Khôi phục khi lỗi
- Nếu thao tác bị chặn do trạng thái khoản chi, gọi `get_expense_detail` hoặc `list_expenses` để kiểm tra trạng thái thực tế, rồi chọn thao tác được phép tiếp theo.
- Nếu đóng/hủy/xóa thất bại, không báo lỗi chung; nêu đúng ràng buộc trạng thái và đề xuất bước hợp lệ.
