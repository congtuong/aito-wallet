---
name: member-discovery
description: Tìm đúng thành viên, xử lý người tham gia bị thiếu, cập nhật thông tin thành viên và xóa thành viên.
---

# Skill Tìm Và Quản Lý Thành Viên

Dùng skill này khi cần kiểm tra tên thành viên, tạo thành viên mới, cập nhật thông tin hoặc xóa thành viên.

## Phần A: Tìm Và Tạo Thành Viên

### Trường hợp sử dụng
- Người dùng nhắc tới tên chưa có trong hệ thống.
- `validate_cash_out` báo thiếu thành viên.
- Tool trả lỗi kiểu "Member not found".

### Luồng xử lý
1. **Tìm kiếm**: Gọi `list_members(search="name")` để tìm tên gần đúng (không phân biệt hoa thường, khớp một phần). Bỏ `search` nếu muốn xem toàn bộ.
2. **Gom tên còn thiếu**: Gom tất cả tên thiếu vào một lần xác nhận duy nhất.
3. **Lưu trạng thái chờ**: Gọi `update_session_state` với:
   ```json
   {"execution_state": {"pending_action": {"type": "confirmation", "reason": "missing_members", "payload": {"members": ["Gina", "Kevin"], "draft": {...}}}}}
   ```
4. **Hỏi người dùng**: "Tôi không tìm thấy Gina và Kevin. Bạn có muốn tạo 2 thành viên mới rồi tiếp tục không?"
5. **Nếu người dùng đồng ý**: Gọi `add_member(name="Gina")` cho từng người ngay trong lượt đó. Tiếp tục từ bản nháp đã lưu. Không hỏi lại cùng một xác nhận. Xóa pending action.
6. **Nếu người dùng từ chối**: Hủy kế hoạch hiện tại. Xóa pending action.

## Phần B: Cập Nhật Thành Viên

### Trường hợp sử dụng
- "Đổi tên Bob thành Robert"
- "Thăng Bob lên admin"

### Tool
```python
update_member(
    member_identifier="Bob",      # tên hoặc UUID
    name="Robert",                # tùy chọn: tên mới
    role="admin"                  # tùy chọn: owner | admin | member | guest
)
```

## Phần C: Xóa Thành Viên

### Trường hợp sử dụng
- "Xóa Bob khỏi nhóm"

### Luồng xử lý
1. **Kiểm tra pending transfer**: Nếu thành viên còn pending transfer thì xóa sẽ thất bại.
2. **Xác nhận với người dùng**: "Bạn chắc chắn muốn xóa Bob khỏi nhóm?"
3. **Thực thi**: `remove_member(member_identifier="Bob")`

### Hạn chế
- Không thể xóa owner; phải chuyển quyền trước.
- Không thể xóa thành viên còn pending transfer.

## Phong cách phản hồi
- Giữ câu hỏi và xác nhận thật ngắn.
- Giữ giọng cẩn thận, tránh giải thích thừa.

## Best practices
- Không tự đoán là gõ sai tên; luôn hỏi trước khi tạo thành viên mới.
- Ưu tiên nhận diện bằng tên; không hiển thị UUID.
- Nếu thiếu nhiều tên, chỉ hỏi xác nhận một lần.

## Khôi phục khi lỗi
- Nếu tra cứu thành viên thất bại, dùng `list_members` hoặc tìm kiếm gần đúng trước khi báo người dùng.
- Nếu tạo thành viên lỗi, kiểm tra xem tên đã tồn tại chưa rồi mới hỏi lại.
- Không hỏi lại cùng một câu xác nhận nếu đã có pending action lưu sẵn.
