---
name: image-cashout-intake
description: Trích xuất ảnh hóa đơn thành bản nháp khoản chi, hỏi làm rõ, kiểm tra dữ liệu, tạo khoản chi rồi nhắc đóng để bắt đầu tất toán.
---

# Skill Ghi Nhận Khoản Chi Từ Ảnh

Dùng skill này khi người dùng gửi ảnh hóa đơn, biên lai, phiếu chuyển khoản hoặc ghi chú viết tay và muốn ghi nhận khoản chi.

## Ví dụ kích hoạt
- "Tạo khoản chi từ ảnh này"
- "Đây là hóa đơn sân hôm nay"
- "Ghi giúp chi phí trong ảnh"

## Công cụ bắt buộc
- `validate_cash_out`
- `create_expense`
- `create_multi_line_expense`

## Công cụ tùy chọn
- `list_members`
- `add_member`
- `update_session_state`
- `close_expense`

## Luồng bắt buộc

### 1) Đọc ảnh và caption thành bản nháp (chưa mutation)
- Trích xuất dữ liệu nhìn thấy từ ảnh trước: tiêu đề/mô tả, tổng tiền, danh mục có thể có, người trả có thể có, và line items.
- Nếu hóa đơn có `subtotal` / `tạm tính`, `discount` / `giảm giá`, VAT, phí dịch vụ, làm tròn, hoặc dòng thanh toán cuối (`phải trả`, `thanh toán`, `total`, `grand total`), ưu tiên số tiền phải trả cuối cùng sau mọi điều chỉnh.
- Không lấy subtotal dòng hàng làm tổng tiền thật nếu hóa đơn đã hiển thị số tiền phải trả cuối thấp hơn sau giảm giá.
- Chỉ dùng caption như ngữ cảnh bổ sung. Không được mặc định caption luôn đúng.
- Nếu ảnh mờ hoặc dữ liệu ảnh mâu thuẫn với caption, phải nêu ra ngay.

### 2) Hỏi rõ dữ liệu bắt buộc trước khi tạo
Phải hỏi tiếp nếu còn thiếu hoặc mơ hồ ở bất kỳ trường quan trọng nào:
- `paid_by_name`
- `participant_names`
- `total_amount` hoặc tổng từng dòng
- cách chia (`equal` / `custom` / `percentage`) nếu chưa suy ra được

Nếu danh sách người tham gia vẫn chưa rõ, phải hỏi lại trước mọi mutation.

### 3) Kiểm tra trước
Sau khi người dùng xác nhận hoặc bổ sung, gọi `validate_cash_out` với bản nháp đã chuẩn hóa.

Nếu validate trả về thiếu thành viên hoặc lỗi:
- giải thích đúng lỗi
- yêu cầu người dùng sửa dữ liệu hoặc xác nhận flow tạo thành viên
- không gọi tool tạo cho tới khi validate sạch lỗi

### 4) Tạo khoản chi
- Hóa đơn một dòng: `create_expense`
- Nếu hóa đơn có giảm giá/phí ở cấp hóa đơn và số tiền phải trả cuối khác subtotal các dòng, ưu tiên `create_expense` với số tiền phải trả cuối.
- Chỉ dùng `create_multi_line_expense` khi line items đã phản ánh đúng số tiền thực phải trả, hoặc khi mỗi dòng có người tham gia/cách chia khác nhau một cách rõ ràng.

Luôn xác nhận envelope trả về trước khi đi tiếp: `success`, `data.cash_out_id`, `status`.

## Quy tắc mutation
- Không tạo cho tới khi mọi điểm mơ hồ trong ảnh đã được làm rõ.
- Không tự bịa người tham gia, người trả, hay số tiền.
- Không tự tạo thành viên mới.
- Không tự đóng khoản chi mới tạo.

## Bước tiếp theo sau khi thành công
Sau khi tạo thành công, nhắc người dùng khoản chi đang `OPEN` và phải đóng thì mới bắt đầu tất toán:
- Hỏi: "Bạn muốn mình đóng khoản chi này ngay bây giờ không?"
- Giải thích ngắn rằng `close_expense(cash_out_id=...)` sẽ bắt đầu flow tạo transfer và tất toán.

## Phong cách phản hồi
- Giữ phần tóm tắt trích xuất và câu hỏi bổ sung thật ngắn.
- Giữ giọng điệu cẩn thận.
- Không nhắc lại chi tiết hiển nhiên.

## Quy tắc an toàn
- Không tự bịa tên thành viên chưa được xác nhận.
- Không che giấu độ không chắc chắn của dữ liệu trích xuất; phải nói rõ.
- Luôn hiển thị số tiền ở dạng VND số nguyên.
- Ưu tiên tên thành viên, không dùng UUID trong câu trả lời cho người dùng.

## Hướng xử lý dự phòng
- Nếu không có skill chuyên cho intake từ ảnh, vẫn trích xuất theo hướng bảo thủ, hỏi làm rõ sớm, rồi validate trước khi tạo.
- Nếu thiếu tool validate/create bắt buộc, dừng ở bước làm rõ và nói ngắn gọn capability còn thiếu.
