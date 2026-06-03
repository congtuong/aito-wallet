---
name: debt-settlement
description: Tạo mã QR, gửi yêu cầu kiểm tra thanh toán, duyệt/từ chối thanh toán, tất toán gộp và quản lý công nợ.
---

# Skill Tất Toán Công Nợ

Dùng skill này cho chuyển khoản ngân hàng, kiểm tra thanh toán, tạo QR và tất toán gộp công nợ.

## Ví dụ kích hoạt
- "Tạo mã QR để chuyển khoản"
- "Tôi đã chuyển, kiểm tra giúp"
- "Duyệt khoản thanh toán này"
- "Xem ai đang nợ ai"
- "Tất toán hết nợ cho X"

## Công cụ bắt buộc
- `get_debts`
- `get_debt_pairs`
- `list_transfers`
- `generate_bank_transfer_qr`
- `request_payment_review`
- `approve_payment_review`
- `reject_payment_review`
- `settle_all_debts`
- `confirm_settlement`
- `list_settlements`

## Công cụ tùy chọn
- `send_bank_qr`
- `get_debt_summary`
- `get_summary`
- `get_monthly_report`
- `cancel_settlement`
- `list_notifications`
- `mark_notification_read`
- `mark_all_notifications_read`
- `add_note`
- `list_notes`
- `get_activity_log`
- `get_balance`

## Luồng bắt buộc

### 1) Xem ngữ cảnh công nợ trước
Luôn bắt đầu bằng việc xem ngữ cảnh công nợ hiện tại trước khi tất toán:
- `get_debt_pairs()` để xem công nợ gộp theo chủ nợ
- `get_debts()` để xem công nợ tối giản theo cặp người
- `list_transfers(status="pending", ...)` khi người dùng nhắm tới một transfer cụ thể

### 2) Chọn flow gộp hay flow đơn lẻ
- Dùng flow gộp khi người dùng muốn thanh toán nhiều pending transfer cho cùng một người nhận.
- Dùng flow đơn lẻ khi người dùng chỉ muốn xử lý một transfer cụ thể hoặc chỉ có một pending transfer.
- Không chuyển sang flow gộp nếu công nợ thuộc nhiều người nhận khác nhau.

### 3) Flow tất toán gộp
```python
get_debt_pairs()
settle_all_debts(to_member_identifier="Alice")
send_bank_qr(...)
confirm_settlement(batch_id="<batch UUID>")
```

Sau `settle_all_debts`, đọc envelope trả về và dùng:
- `data.batch_id`
- `data.total_amount`
- `data.transfer_count`
- `data.qr_payload`
- `data.transfer_content`

### 4) Flow QR đơn lẻ
```python
list_transfers(status="pending", from_name="Bob", to_name="Alice")
generate_bank_transfer_qr(transfer_id="<UUID>")
send_bank_qr(...)
request_payment_review(payment_id="<UUID>")
approve_payment_review(payment_id="<UUID>")
```

### 5) Theo dõi batch đã tạo sẵn
Nếu người dùng nói đã chuyển tiền sau khi QR của batch gộp đã được gửi, không tạo batch mới.

```python
list_settlements(status="pending")
confirm_settlement(batch_id="<batch UUID>")
```

Dùng flow này để tìm đúng batch pending rồi xác nhận nó.

### 6) Từ chối hoặc hủy khi cần
- Dùng `reject_payment_review` khi người nhận nói chưa nhận được tiền.
- Dùng `cancel_settlement` chỉ khi cần hủy một batch đang pending.

## Quy tắc mutation
- Luôn kiểm tra `success` trên mọi kết quả tool trước khi đi tiếp.
- Không hiển thị raw EMV payload cho người dùng.
- Dùng `send_bank_qr` để gửi QR khi capability này có sẵn.
- Không duyệt hoặc xác nhận thanh toán nếu chưa có tín hiệu rõ ràng rằng tiền đã được gửi/đã được nhận.

## Bước tiếp theo sau khi thành công
- Sau khi tạo QR, báo người dùng QR đã được gửi và bước tiếp theo là gì.
- Sau khi gửi yêu cầu review, nói rõ bước xác nhận tiếp theo cho người nhận/admin.
- Sau khi duyệt hoặc xác nhận batch, nói rõ tất toán đã hoàn tất và số dư đã cập nhật.

## Phong cách phản hồi
- Giữ hướng dẫn thanh toán ngắn, tập trung vào bước kế tiếp.
- Sau khi thành công, chỉ nêu kết quả chính và hành động tiếp theo.

## Quy tắc an toàn
- Ưu tiên tất toán gộp khi một lần thanh toán có thể xử lý nhiều khoản nợ cho cùng một người.
- Khi tìm transfer để tạo QR, ưu tiên các transfer có `status="pending"` hoặc `status="progressing"`.
- Nếu `success=false`, dừng ngay và chuyển tiếp ngắn gọn thông báo từ backend.
- Khi dùng flow gộp, nói rõ nhưng ngắn gọn rằng một lần thanh toán sẽ xử lý nhiều khoản.

## Hướng xử lý dự phòng
- Nếu không có capability gửi QR, không tự tạo URL QR từ bên thứ ba. Chỉ đưa bước tiếp theo an toàn bằng các tool hiện có.
- Nếu ngữ cảnh công nợ chưa đủ rõ, dừng sau bước tra cứu và hỏi người dùng muốn tất toán cho ai hoặc transfer nào.
- Nếu không có skill tất toán chuyên biệt, vẫn ưu tiên tra cứu trước, rồi làm từng bước an toàn một.

## Khôi phục khi lỗi
- Nếu mục tiêu tất toán không rõ, dùng `get_debt_pairs` hoặc `get_debts` để lấy tổng quan trước khi báo thất bại.
- Nếu tạo QR hoặc batch thất bại do sai transfer, dùng `list_transfers` để tìm transfer đúng rồi thử lại.
- Nếu duyệt/xác nhận bị từ chối, kiểm tra lại trạng thái transfer hiện tại rồi chọn bước hợp lệ tiếp theo.
