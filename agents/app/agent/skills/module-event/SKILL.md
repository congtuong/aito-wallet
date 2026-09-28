---
name: module-event
description: Lịch đánh cầu lông, vote, close voting, convert thành expense. Use khi user nói "event", "lịch đánh", "vote", "đóng voting", "chuyển thành expense", "event tuần này".
tools_used: [list_events, create_event, event_vote, event_close_voting, event_convert, cancel_event]
routing_rules:
  - "vote yes/no" → event_vote(event_id, vote=yes|no)
  - "đóng voting" / "close voting" → event_close_voting(event_id)
  - "chuyển thành expense" / "convert event" → event_convert(event_id)
  - "đổi giờ/venue" → KHÔNG có tool trực tiếp; dùng cancel_event + create_event mới
priority_routing:
  - create_event CHẤP NHẬN đủ required (day, time, venue, creator_name) + user nói "Tạo đi"/"ok" → gọi NGAY
  - KHÔNG ép user qua turn confirm khi ý đã rõ
examples:
  - user: "event tuần này có gì?" / "event nào sắp tới"
    seq: [list_events(period=week|upcoming)]
  - user: "tạo event badminton tối thứ 7 lúc 19:00, sân A, Alice tạo, mời Bob Cuong Dung. Tạo đi."
    seq: [create_event(day=sat, time=19:00, venue=sân A, creator=Alice, invitees=[Bob,Cuong,Dung])]
  - user: "vote yes cho event vừa tạo"
    seq: [event_vote(event_id, vote=yes)]   # từ last_event_id
  - user: "vote no"
    seq: [event_vote(event_id, vote=no)]   # từ last_event_id
  - user: "đóng voting event đó"
    seq: [event_close_voting(event_id)]
  - user: "chuyển event thành expense"
    seq: [event_convert(event_id)]
---

# Module Event

Lịch đánh cầu — read + vote + amend + create. KHÔNG mutation tài chính.

## Sub-flow A — Discover

`list_events(period?, date?, status?)`:

- "tuần này" → `period=week` (default).
- "sắp tới" / "upcoming" → `status=scheduled`.
- "đã qua" → `status=completed|cancelled`.
- KHÔNG filter → all.

Trình bày: tên event + ngày giờ + venue + số vote yes/no + status. KHÔNG UUID.

## Sub-flow B — Vote

User nói "vote yes/no":

1. Nếu event đã rõ (user nói tên/giờ) → `list_events` lọc → `vote_on_event(event_id, vote)`.
2. Nếu chỉ nói "vote yes" + có `last_event_id` từ `list_events` gần nhất → dùng luôn.
3. KHÔNG rõ event nào + KHÔNG có state → hỏi "Event nào? Có thể vote yes / no / maybe."

## Sub-flow C — Amend (2 bước confirm)

User nói "đổi sang 8pm" / "đổi venue" / "dời sang thứ 8":

```
turn 1: list_events (xác định event) → ask("xác nhận sửa <field> = <new_value>?")
turn 2: amend_event(event_id, field=new_value)
```

Vài tool `amend_event` yêu cầu confirm riêng 1 call nữa (vd cần `confirm=true` để áp dụng). Nếu response yêu cầu confirm → gọi `amend_event(event_id, confirm=true)` NGAY trong cùng turn.

## Sub-flow D — Create

User nói "tạo event thứ 7 7pm cầu A":

```
NẾU thiếu required (day / time / venue / creator_name) → ask 1 câu hỏi ngắn.
NẾU đủ required + user KHÔNG nói "Tạo đi"/"ok tạo"/"confirm" → ask "xác nhận tạo event <day> <time> tại <venue>?"
NẾU đủ required + user NÓI "Tạo đi"/"ok tạo"/"confirm" → create_event(...) NGAY turn đó.
```

Required: day, time, venue, creator_name. Optional: capacity, notes, recurrence, invitees.

**Confirmation bypass:** affirmative directive trong cùng turn ("tạo event thứ 7 7pm sân A, Alice tạo. Tạo đi.") → KHÔNG hỏi lại, gọi create_event luôn.

## Confirm rules

| Tool | Confirm? |
|---|---|
| `list_events` | KHÔNG |
| `vote_on_event` | KHÔNG (user đã chọn yes/no rõ) |
| `amend_event` | LUÔN hỏi (1 turn riêng) |
| `create_event` | LUÔN hỏi |
| `cancel_event` | LUÔN hỏi (phá hủy vote) |

## Cross-turn state

`last_event_id` set sau `list_events` chọn 1 event, hoặc sau `vote_on_event` / `amend_event` / `create_event`. User nói "vote yes" tiếp theo → dùng `last_event_id`.

## Quy tắc cứng

- KHÔNG tự tạo event khi THIẾU required field (day / time / venue / creator_name).
- KHÔNG vote khi không biết event nào (không có state + user không nói rõ) — hỏi.
- KHÔNG amend 1 phát mà chưa confirm riêng.
- KHÔNG cancel event khi đã có vote nhiều người mà chưa thông báo.
- Confirmation bypass: user cung cấp đủ required + nói "Tạo đi"/"ok"/"confirm" → KHÔNG hỏi thêm.
- Retry cùng tool cùng args tối đa 2 lần.
