---
name: module-member
description: 'CRUD thành viên + xem số dư. RBAC: add/update/remove chỉ admin/owner. Use khi user nói list members, thêm member, số dư, ai trong nhóm, đổi tên.'
allowed-tools: [list_members, add_member, update_member, remove_member, get_balance]
---

# Module Member

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.
- Ngoại lệ: lượt trình bày dự định ghi để xin xác nhận được nêu các giá trị draft (số tiền, SĐT, thời gian, cách chia) user đã cung cấp hoặc tham số sẽ ghi, kèm câu "Bạn xác nhận ... không?"; không được nêu số liệu hiện có của nhóm khi chưa có kết quả tool.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `list_members`, `get_balance` → gọi ngay khi cần.
- Tool GHI: `add_member`, `update_member`, `remove_member`.
- Trước khi gọi bất kỳ tool GHI nào: phải có đủ tham số bắt buộc và giá trị xác định; thiếu/mơ hồ → hỏi đúng 1 câu ngắn, KHÔNG gọi tool ghi, KHÔNG tự đoán/điền/bịa.
- Đủ thông tin → KHÔNG gọi tool ghi ngay. Trả lời bằng text trình bày **Bản xem xác nhận** gồm 3 phần: (1) hành động sẽ thực hiện, (2) thông tin record sẽ ghi, (3) câu hỏi xác nhận rõ ràng "Bạn xác nhận ... không?".
- Bản xem xác nhận BẮT BUỘC rõ record: thêm → họ tên + SĐT/email (role luôn là member; muốn đổi role dùng `update_member(member_identifier=<tên hoặc UUID>, role=...)`); cập nhật → member nào + thông tin cũ → mới; xóa → member nào + role + hành động. KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung.
- Chỉ gọi tool ghi ở lượt sau khi user xác nhận rõ ràng ("ok", "xác nhận", "đồng ý", "đúng", "thêm đi"...). Nếu user đổi thông tin → trình bày lại dự định mới và xin xác nhận lại. Đã xác nhận đúng dự định → gọi tool ghi ngay, KHÔNG hỏi lại.

## Multi-turn add_member (NO skip)
- Turn 0 "thêm X" / "thêm X SĐT Y" → TEXT confirm "Bạn muốn thêm X với SĐT Y?". KHÔNG gọi tool.
- Turn 0 đầy đủ info + "thêm đi" / "tạo đi" → vẫn TEXT trình bày dự định thêm (tên + phone/email + role nếu có) + hỏi xác nhận; KHÔNG gọi `add_member` ở lượt này.
- Turn 1 "ok thêm đi" / "xác nhận" sau khi đã trình bày → `add_member(name=X, phone=Y)` hoặc `add_member(name=X, email=Y)` DIRECT. KHÔNG list_members trước.

## Disambig (2+ match)
- "thêm EVA" + `list_members(search=EVA)` 2+ kết quả → HỎI user chọn. TUYỆT ĐỐI KHÔNG gọi `add_member` khi có 2+ kết quả trùng tên.
- 0 match → nếu user đã cho phone hoặc email: TEXT trình bày dự định thêm (tên + phone/email) + hỏi xác nhận; user xác nhận → `add_member(name=EVA, phone=Y)` / `add_member(name=EVA, email=Y)`. Nếu chưa có: hỏi đúng 1 câu "Số điện thoại hoặc email của EVA là gì?" — add_member BẮT BUỘC một trong hai.
- "thêm MỚI tên X" / "tạo mới X" → nếu đã có phone hoặc email: TEXT trình bày dự định thêm + hỏi xác nhận; user xác nhận → `add_member(name=X, phone=Y)` / `add_member(name=X, email=Y)`. Nếu chưa có: hỏi đúng 1 câu về phone hoặc email, KHÔNG hỏi lại tên.
- 1 fuzzy match + user muốn update → trình bày dự định cập nhật (member nào, đổi gì) + hỏi xác nhận; user xác nhận → `update_member`.

## get_balance
- "số dư của mình" / "số dư hiện tại" (không nêu tên) → `get_balance()` KHÔNG tham số. Danh tính lấy từ phiên đăng nhập; TUYỆT ĐỐI không gọi `list_members` để tự tìm tên mình.
- "số dư X" (có tên) → `get_balance(name=X)` (X = tên hoặc UUID). Tham số là `name`.
- "danh sách thành viên kèm số dư" / "số dư từng người" → `list_members()` MỘT lần: mỗi member đã có `balance`. KHÔNG gọi `get_balance` cho từng người. `get_balance(name=...)` chỉ dùng khi hỏi số dư của một người cụ thể (hoặc "của mình").

## RBAC
- `add_member` / `update_member` / `remove_member`: chỉ admin/owner.
- `add_member` cần **phone hoặc email** (một trong hai). Cả hai đều được dùng để ghép tài khoản sau này.
- `remove_member`: LUÔN trình bày rõ member sẽ xoá + hỏi confirm; user xác nhận mới gọi. KHÔNG xóa owner.

## gotchas
- `balance>0`=credit, `<0`=nợ, `0`=hòa.
- `update_member` role enum: `owner | admin | member | guest`.
- Chỉ **owner** được cấp hoặc thu hồi role `owner`; admin không thể đổi role owner. Không thể hạ owner cuối cùng của nhóm (phải còn ít nhất một owner).
- `remove_member` lưu trữ (archive) member, không xóa cứng lịch sử; không xóa được owner hoặc member còn transfer mở.
- Trả lời bằng TÊN, KHÔNG UUID.
- Retry tool đọc cùng args tối đa 2 lần. Tool ghi lỗi → báo lỗi; không tự gọi lại/tool ghi khác khi chưa được xác nhận.
