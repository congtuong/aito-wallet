---
name: module-event
description: 'Lịch đánh cầu lông — tạo / list / vote / đóng vote / chuyển thành expense. Use khi user nói event, lịch đánh, sự kiện, điểm danh, vote.'
allowed-tools: [list_events, create_event, event_vote, event_close_voting, event_convert]
---

# Module Event

## Trạng thái
`open` (đang điểm danh) → `voting_closed` → `converted` (đã thành expense).
`cancelled` chỉ tồn tại trong DB — **không có tool huỷ/sửa event**.

## Routing (NO skip)
- "event tuần này" / "lịch đánh" / "sắp tới" → `list_events()` rồi lọc ngày trong kết quả.
  `status_filter` chỉ nhận `open | voting_closed | converted | cancelled`; chỉ truyền khi user hỏi rõ trạng thái.
- "tạo event" + có title + ngày giờ → `create_event(...)` NGAY turn đó.
  - Người tạo là member đang đăng nhập; KHÔNG hỏi ai tạo, KHÔNG list trước.
  - "tối thứ 7 lúc 19:00" → `start_time` ISO-8601 giờ địa phương, `end_time` = start + 2h.
  - Người được mời ghi vào `description`; venue ghi vào `location`.
- Thiếu title hoặc ngày giờ → hỏi đúng 1 câu ngắn.
- "điểm danh" / "vote" / "tham gia" → `event_vote(event_id=last_event_id)`.
  Tool chỉ ghi RSVP `yes` cho member đang đăng nhập; không có tham số vote.
- "đóng vote" / "chốt danh sách" → `event_close_voting(event_id=last_event_id)`.
- "chuyển thành expense" → `event_convert(event_id=last_event_id)`; thiếu tổng tiền thì hỏi.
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
- Lưu `event_id` vào `execution_state.last_event_id` sau create/list/vote/close/convert.
- Retry cùng tool cùng args tối đa 2 lần.
- Sau `event_close_voting`, nếu user muốn tạo expense thì emit `event_convert` ngay trong cùng turn.
