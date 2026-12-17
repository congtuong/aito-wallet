---
name: module-event
description: 'Lịch đánh cầu lông — tạo / list / vote / đóng vote / chuyển thành expense. Use khi user nói event, lịch đánh, sự kiện, điểm danh, vote.'
allowed-tools: [list_events, create_event, event_vote, event_close_voting, event_convert, get_or_create_share_token]
---

# Module Event

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.
- Ngoại lệ: lượt trình bày dự định ghi để xin xác nhận được nêu các giá trị draft (số tiền, SĐT, thời gian, cách chia) user đã cung cấp hoặc tham số sẽ ghi, kèm câu "Bạn xác nhận ... không?"; không được nêu số liệu hiện có của nhóm khi chưa có kết quả tool.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `list_events` → gọi ngay khi cần.
- Tool GHI: `create_event`, `event_vote`, `event_close_voting`, `event_convert`, `get_or_create_share_token`.
- Trước khi gọi bất kỳ tool GHI nào: phải có đủ tham số bắt buộc và giá trị xác định; thiếu/mơ hồ → hỏi đúng 1 câu ngắn, KHÔNG gọi tool ghi, KHÔNG tự đoán/điền/bịa.
- Đủ thông tin → KHÔNG gọi tool ghi ngay. Trả lời bằng text trình bày **Bản xem xác nhận** gồm 3 phần: (1) hành động sẽ thực hiện, (2) thông tin record sẽ ghi, (3) câu hỏi xác nhận rõ ràng "Bạn xác nhận ... không?".
- Bản xem xác nhận BẮT BUỘC rõ record: tạo → tiêu đề, ngày giờ bắt đầu/kết thúc (giờ địa phương), địa điểm, mô tả/người mời; vote → event nào (tiêu đề + ngày giờ) và RSVP yes cho bạn; đóng vote → event nào + trạng thái; chuyển expense → event nào + tổng tiền + người tham gia/người trả. KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung.
- Chỉ gọi tool ghi ở lượt sau khi user xác nhận rõ ràng ("ok", "xác nhận", "đồng ý", "đúng", "tạo đi"...). Nếu user đổi thông tin → trình bày lại dự định mới và xin xác nhận lại. Đã xác nhận đúng dự định → gọi tool ghi ngay, KHÔNG hỏi lại.

## Trạng thái
`open` (đang điểm danh) → `voting_closed` → `converted` (đã thành expense).
`cancelled` chỉ tồn tại trong DB — **không có tool huỷ/sửa event**.

## Routing (NO skip)
- "event tuần này" / "lịch đánh" / "sắp tới" → `list_events()` rồi lọc ngày trong kết quả.
  `status_filter` chỉ nhận `open | voting_closed | converted | cancelled`; chỉ truyền khi user hỏi rõ trạng thái.
- "tạo event" + có title + ngày giờ → TEXT trình bày dự định tạo event + thông tin cụ thể (title, start_time, end_time, location, description) + hỏi xác nhận; user xác nhận → `create_event(...)`.
  - Người tạo là member đang đăng nhập; KHÔNG hỏi ai tạo, KHÔNG list trước.
  - "tối thứ 7 lúc 19:00" → `start_time` ISO-8601 giờ địa phương, `end_time` = start + 2h.
  - Người được mời ghi vào `description`; venue ghi vào `location`.
- Thiếu title hoặc ngày giờ → hỏi đúng 1 câu ngắn.
- "điểm danh" / "vote" / "tham gia" → TEXT trình bày dự định ghi RSVP `yes` cho bạn vào event nào + hỏi xác nhận; user xác nhận → `event_vote(event_id=last_event_id)`.
  Tool chỉ ghi RSVP `yes` cho member đang đăng nhập; không có tham số vote.
- "đóng vote" / "chốt danh sách" → TEXT trình bày dự định đóng vote event nào + hỏi xác nhận; user xác nhận → `event_close_voting(event_id=last_event_id)`.
- "chuyển thành expense" → TEXT trình bày dự định chuyển event nào thành expense + tổng tiền + người trả + cách chia (voters chia đều mặc định) + hỏi xác nhận; thiếu tổng tiền hoặc người trả thì hỏi. User xác nhận → `event_convert(event_id=last_event_id, paid_by_member_id=<tên hoặc UUID người trả>, category=booking, total_amount=<tổng>, split_type=equal)` (`paid_by_member_id` nhận tên hoặc UUID; `split_type` hợp lệ: `equal | custom | percentage | host_pays_all`).
- "link lịch iCal / share lịch" → TEXT trình bày dự định lấy link lịch chia sẻ của nhóm (hoặc xoay token nếu user yêu cầu) + xin xác nhận; user xác nhận → `get_or_create_share_token()` (xoay token: `get_or_create_share_token(rotate=true)`). Không in raw token quá dài; trả link/trạng thái ngắn gọn. Token này là link lịch iCal của cả nhóm, không phải link riêng từng event.
- "sửa event" / "đổi giờ" / "đổi địa điểm" / "huỷ event" → **không có tool**:
  nói rõ phải sửa/huỷ trong app (sheet sự kiện), KHÔNG bịa `cancel_event`/`update_event`.

## Side effects cần nhớ
- `create_event` (MCP path) tự ghi thông báo `event_created` **in-app** cho mọi
  member active (trừ người tạo); không gửi email/Telegram và không cần gọi
  tool thông báo. Tạo event qua API backend mới phát thêm Telegram/email theo
  preference.
- Khi `event_convert`, chỉ người đã điểm danh (và người trả) nhận thông báo chi phí.
- Staff có thể ghi RSVP thay người chưa phản hồi, nhưng chỉ **trong app** —
  MCP không có tool này.

## gotchas
- Trình bày: tên + ngày giờ + địa điểm + số vote yes/no + trạng thái; KHÔNG UUID.
- Hỏi "sự kiện đó có ai còn nợ tiền không": không có công cụ nối sự kiện → khoản chi → transfer. Nếu lượt này có `get_pairwise_debts` (tool đọc mở thêm cho câu hỏi tra cứu), chỉ báo số nợ hiện có toàn nhóm và nói rõ KHÔNG quy được các khoản nợ về một sự kiện; TUYỆT ĐỐI không gán tên người nợ "cho sự kiện này".
- Lưu `event_id` vào `execution_state.last_event_id` sau create/list/vote/close/convert.
- Retry tool đọc cùng args tối đa 2 lần. Tool ghi lỗi → báo lỗi; không tự gọi lại/tool ghi khác khi chưa được xác nhận.
- Sau `event_close_voting`, nếu user muốn tạo expense thì trình bày dự định `event_convert` + xin xác nhận; user xác nhận rồi mới emit tool trong turn đó.
