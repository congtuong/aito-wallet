---
name: payment-processing
description: Ghi nhận thanh toán tiền mặt và hướng dẫn thành viên hoàn tất các khoản chuyển tiền đang chờ.
---

# Skill Xử Lý Thanh Toán

Dùng skill này khi thành viên muốn trả nợ hoặc ghi nhận một khoản thanh toán tiền mặt.

## Trường hợp sử dụng
- "Bob trả Alice 100k tiền mặt"
- "Tôi đã chuyển tiền rồi"
- "Tôi đã chuyển khoản rồi"

## Luồng xử lý

### Bước 1 — Ưu tiên tất toán gộp trước
Nếu người dùng muốn thanh toán nhiều pending transfer cho cùng một người nhận, hoặc nói kiểu "tất toán", "trả hết", "thanh toán toàn bộ" cho một người, KHÔNG bắt đầu bằng việc liệt kê từng transfer riêng lẻ.

Hãy dùng flow của skill `debt-settlement` trước:
1. `get_debt_pairs()`
2. `settle_all_debts(to_member_identifier="Alice")`
3. `send_bank_qr(...)`
4. Sau khi trả tiền: `confirm_settlement(batch_id="<UUID>")`

Nếu người dùng nói đã chuyển tiền sau khi mã QR tất toán gộp đã được gửi, không tạo batch mới.
Hãy dùng lại batch hiện có rồi chuyển sang bước xác nhận:
1. `list_settlements(status="pending")`
2. Tìm batch pending tương ứng
3. `confirm_settlement(batch_id="<UUID>")`

### Bước 2a — Chuyển khoản ngân hàng cho một transfer cụ thể
Dùng khi người dùng muốn thanh toán đúng một transfer cụ thể, hoặc chỉ có một pending transfer:
1. `list_transfers(status="pending", from_name="Bob", to_name="Alice")` → tìm UUID transfer phù hợp
2. `generate_bank_transfer_qr(transfer_id="<UUID>")` → lấy thông tin ngân hàng + QR
3. `send_bank_qr(...)` → gửi ảnh QR qua Telegram
4. Sau khi trả tiền: `request_payment_review(payment_id="<UUID>")` → trạng thái: `progressing`
5. Người nhận xác nhận: `approve_payment_review(payment_id="<UUID>")` → trạng thái: `completed`

### Bước 2b — Thanh toán tiền mặt
Nếu người trả xác nhận đã trả tiền mặt:
```python
request_payment_review(payment_id="<UUID>")
```
Sau đó người nhận xác nhận đã nhận tiền:
```python
approve_payment_review(payment_id="<UUID>")
```
Việc này chuyển trạng thái `pending` → `progressing` → `completed` và cập nhật số dư.

### Bước 3 — Xác nhận kết quả
Có thể gọi thêm `get_balance(name="Bob")` để hiển thị số dư mới.

## Không có pending transfer?
Nếu không có pending transfer giữa hai thành viên:
- Kiểm tra `get_debts()` để xem tổng quan công nợ.
- Transfer chỉ được tạo khi đóng khoản chi (`close_expense`).
- Hướng dẫn người dùng đóng khoản chi liên quan trước để sinh pending transfer.

## Tool bổ sung

### Xem tổng quan công nợ nhóm
```python
get_debt_summary()
```
Trả về số pending transfer, số khoản đang xử lý, và tổng tiền còn nợ.

### Xóa transfer
```python
delete_transfer(transfer_id="<UUID>")
```
Chỉ dùng khi người dùng yêu cầu hoàn tác transfer một cách rõ ràng.

## Phong cách phản hồi
- Giữ cập nhật thanh toán ngắn, tập trung vào bước tiếp theo.
- Giữ giọng vận hành rõ ràng, không bình luận thừa.

## Best practices
- Nếu có nhiều pending transfer tới cùng một người nhận, ưu tiên tất toán gộp trước.
- Chỉ hỏi chọn transfer nào khi người dùng thật sự muốn xử lý một transfer cụ thể.
- Với chuyển khoản ngân hàng, luôn dùng flow QR của skill `debt-settlement`.
- Với tiền mặt, cả hai bên đều phải xác nhận (request + approve).
