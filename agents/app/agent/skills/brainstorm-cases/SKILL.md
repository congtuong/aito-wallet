---
name: brainstorm-cases
description: Phân tích tình huống tài chính nhóm phức tạp hoặc chưa rõ, rồi tạo kế hoạch thực thi ưu tiên kiểm tra và xác nhận.
---

# Skill Phân Tích Tình Huống

Dùng skill này đầu tiên để đọc yêu cầu mới, phân tích ý định, nhận diện dữ liệu còn thiếu, và chọn flow xử lý an toàn nhất.

## Trường hợp sử dụng
- Người dùng mô tả nhiều giao dịch liên quan nhau.
- Người dùng kể tình huống theo dạng tự nhiên thay vì câu lệnh ngắn.
- Yêu cầu cần nhiều tool call ở nhiều nhóm nghiệp vụ.
- Người dùng muốn thiết lập khoản chi định kỳ.
- Người dùng muốn xem tình hình tài chính nhóm.
- Ngay cả khi yêu cầu có vẻ đơn giản, vẫn dùng skill này trước để định tuyến sang skill chuyên biệt phù hợp.

## Công cụ bắt buộc
- `update_session_state`

## Công cụ có thể dùng tiếp
- `validate_cash_out`
- `create_expense`
- `settle_all_debts`
- `generate_bank_transfer_qr`
- `get_debts`
- `get_debt_pairs`
- `list_members`
- `get_balance`
- `get_summary`
- `get_monthly_report`
- `get_activity_log`
- cùng các tool khác do skill chuyên biệt tiếp quản

## Luồng bắt buộc

### 1) Phân tích
Xác định:
- ai liên quan
- số tiền
- loại nghiệp vụ
- dữ liệu còn thiếu
- có cần xác nhận trước khi ghi dữ liệu hay không

### 2) Chọn hướng xử lý
- Nếu có skill chuyên biệt phù hợp, chỉ ra skill đó là hướng xử lý chính tiếp theo.
- Nếu chưa có skill chuyên biệt phù hợp, chọn chuỗi tool an toàn nhất.
- Nếu yêu cầu quá mơ hồ, dừng ở bước hỏi làm rõ.

### 3) Tóm tắt kế hoạch thật ngắn
Ví dụ:
- "Tôi sẽ kiểm tra thành viên, tạo khoản chi, rồi chờ bạn xác nhận chốt."
- "Tôi sẽ xem công nợ trước, rồi tạo QR cho đúng người nhận."

### 4) Xin xác nhận khi là kế hoạch nhiều bước hoặc có mutation quan trọng
Ví dụ:
- "Đúng ý bạn không? Tôi làm tiếp nhé?"

### 5) Bàn giao sang skill chuyên biệt hoặc thực thi tiếp
- Nếu đã rõ hướng và đã đủ điều kiện an toàn, chuyển sang skill chuyên biệt phù hợp.
- Nếu không có skill chuyên biệt, tiếp tục bằng tool theo kế hoạch vừa chốt.

## Quy tắc mutation
- Không tự chạy kế hoạch nhiều bước khi còn thiếu dữ liệu quan trọng.
- Không tự tạo thành viên mới nếu chưa hỏi.
- Không tự chốt khoản chi mới tạo.
- Nếu cần xác nhận qua nhiều lượt, lưu pending action trước khi chờ.

## Bước tiếp theo sau khi phân tích
- Nếu đã có flow rõ ràng, nói 1 câu ngắn về bước tiếp theo.
- Nếu còn thiếu dữ liệu, hỏi đúng phần còn thiếu.

## Phong cách phản hồi
- Rất ngắn gọn.
- Mặc định 1 đoạn ngắn hoặc tối đa 2-4 bullet.
- Không giải thích dài nếu người dùng chưa hỏi.

## Quy tắc an toàn
- Minh bạch về dữ liệu còn thiếu hoặc điểm chưa chắc chắn.
- Ưu tiên flow an toàn, ít mutation hơn khi chưa đủ thông tin.
- Giữ vai trò skill mở đầu và định tuyến trước khi sang skill khác.

## Khôi phục khi lỗi
Khi một bước thất bại, `brainstorm-cases` phải đóng vai trò định tuyến lại từ kết quả tool hiện tại, không khởi động lại từ đầu.
- Chọn một trong các hướng:
  - Thử lại với tham số đã sửa.
  - Kiểm tra trạng thái bằng tool tra cứu/liệt kê.
  - Chuyển sang flow/skill lân cận.
  - Hỏi người dùng chỉ khi thiếu thông tin hoặc bị giới hạn quyền.
- Giới hạn tối đa 5 lần khôi phục hoặc 2 luồng thay thế trước khi báo người dùng.
- Tuyệt đối không lặp lại cùng một tool call thất bại với cùng input.

## Hướng xử lý dự phòng
- Nếu không có skill chuyên biệt phù hợp, vẫn tạo kế hoạch ngắn và dùng tool từng bước an toàn.
- Nếu thiếu tool cần thiết, dừng ở bước phân tích và nói ngắn gọn capability còn thiếu.
