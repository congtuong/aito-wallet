---
name: module-event
description: 'Lịch đánh cầu lông — list / vote / close voting / convert thành expense / cancel. Use khi user nói event, lịch đánh, vote, sửa giờ.'
allowed-tools: [list_events, create_event, event_vote, event_close_voting, event_convert]
---

# Module Event

## State machine
`open (đang vote) → voting_closed → scheduled → completed`. `open → cancelled`. `voting_closed → expense created (event.status=converted)`.

## Routing (NO skip)
- "event tuần này" / "lịch đánh" / "sắp tới" → `list_events()` (không có tham số lọc theo tuần). Lọc theo ngày trong kết quả và trả lời. Tool chỉ nhận `status_filter` ∈ open | voting_closed | converted | cancelled — dùng khi user hỏi rõ trạng thái.
- "tạo event" + có title + ngày giờ → `create_event(title=..., start_time=..., end_time=..., location=..., description=...)` NGAY turn đó. KHÔNG cần "Tạo đi", KHÔNG list_events trước, KHÔNG hỏi ai là người tạo (người tạo là thành viên đang đăng nhập).
  - "tối thứ 7 lúc 19:00" → `start_time` = ISO-8601 của thứ 7 sắp tới lúc 19:00 (giờ địa phương), `end_time` = start + 2h.
  - Người được mời ("mời Bob, Cuong, Dung") ghi vào `description`.
  - Venue ("sân A") → `location`.
- THIẾU title hoặc ngày giờ → hỏi 1 câu ngắn.
- "vote yes cho event X" → `event_vote(event_id=last_event_id)`. Tool KHÔNG có tham số `vote`: vote của thành viên đang đăng nhập là "yes". KHÔNG có state + không rõ event → hỏi.
- "đóng voting" → `event_close_voting(event_id=last_event_id)`.
- "chuyển event thành expense" → `event_convert(event_id=last_event_id)`. Nếu thiếu total_amount → hỏi.

## Amend (không có tool update)
"đổi sang 8pm" / "đổi venue" / "dời sang thứ 8":
- turn 1: `list_events` → hỏi confirm sửa.
- turn 2: `cancel_event` → `create_event` mới với field updated.

## gotchas
- Trình bày event: tên + ngày giờ + venue + số vote yes/no + status. KHÔNG UUID.
- `cancel_event` event đã scheduled có nhiều vote → LUÔN hỏi confirm.
- LƯU `event_id` → `execution_state.last_event_id` sau create/list/vote/close_voting/convert.
- Retry cùng tool cùng args tối đa 2 lần.

## CHAIN FOLLOW-UP (NO skip, NO re-prompt)
MỖI lượt có tool action: KẾT THÚC turn = EMIT tool call, KHÔNG chỉ text.
- `event_close_voting` → `event_convert(event_id=last_event_id)` NGAY cùng turn khi user nói "chuyển thành expense".
- Sau create/list/vote/close_voting/convert → LƯU `event_id` vào `execution_state.last_event_id`. Turn sau dùng `last_event_id`, KHÔNG list lại.
- Hành vi CẤM: text-only response mô tả "đã đóng voting, bạn muốn gì tiếp" mà KHÔNG emit tool_call.
