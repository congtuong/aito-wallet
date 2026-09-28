---
name: module-recurring
description: Template chi phí định kỳ (weekly, custom) + execute + pause/resume. Use khi user nói "đặt lịch", "mỗi tuần", "recurring", "chạy recurring", "tạm dừng", "tiếp tục".
tools_used: [create_recurring, list_recurring, execute_recurring, toggle_recurring, update_recurring, delete_recurring]
required_params:
  create_recurring:
    - created_by_name (tên người tạo = current member_id user)
    - paid_by_name (người trả)
    - title (mô tả ngắn)
    - category (MỘT TRONG: booking | ministop | coaching | equipment | other)
    - total_amount (int VND)
    - cron_pattern (weekly:mon|tue|wed|thu|fri|sat|sun HOẶC monthly:1..31)
    - participant_names (list tên, chia đều nếu split_type=equal)
    - split_type (default "equal")
cadence_mapping:
  "thứ 2": "weekly:mon"
  "thứ 3": "weekly:tue"   # LƯU Ý: weekly:TUE = thứ 3 theo ISO, KHÔNG weekly:wed
  "thứ 3 (VN)": "weekly:wed"   # theo tiếng Việt: thứ 3 = Wednesday
  "thứ 4": "weekly:thu"
  "thứ 5": "weekly:thu"
  "thứ 6": "weekly:fri"
  "thứ 7": "weekly:sat"
  "chủ nhật": "weekly:sun"
category_mapping:
  "cầu sân / sân / booking sân": "booking"
  "nước / ministop / đồ uống": "ministop"
  "huấn luyện / coach / thầy": "coaching"
  "vợt / cầu / giày / đồ": "equipment"
  "khác": "other"
priority_routing:
  - create_recurring CHẤP NHẬN đủ required (created_by_name, paid_by_name, title, category, total_amount, cron_pattern, participant_names) + user nói "Tạo đi"/"ok" → gọi NGAY turn đó
  - KHÔNG ép user qua turn confirm khi ý đã rõ
  - toggle_recurring KHÔNG cần confirm (pause/resume, dễ revert)
examples:
  - user: "đặt lịch cầu sân mỗi tối thứ 3 lúc 19:00, 200,000 VND/buổi, Alice trả, chia đều cho Alice Bob Cuong Dung. Tạo đi."
    seq: [create_recurring(title="Cầu sân tối thứ 3", category=booking, total_amount=200000, cron_pattern=weekly:wed, paid_by_name=Alice, participant_names=[Alice,Bob,Cuong,Dung], created_by_name=current_user)]
  - user: "liệt kê recurring hiện tại"
    seq: [list_recurring()]
  - user: "tạm dừng recurring cầu sân vừa tạo"
    seq: [list_recurring(), toggle_recurring(recurring_id=matched_id, active=false)]
  - user: "đặt lịch cầu sân hàng tuần"   # VAGUE
    seq: [ask("Thứ mấy? Giờ nào? Bao nhiêu tiền? Ai trả? Ai tham gia?")]
  - user: "thứ 3 và thứ 6, 7h tối, 200k mỗi buổi, Alice trả, chia đều cho Alice Bob Cuong Dung. Tạo đi."
    seq: [create_recurring(cron_pattern=weekly:wed), create_recurring(cron_pattern=weekly:fri)]
  - user: "chạy recurring cầu sân thứ 3 nào"
    seq: [execute_recurring(recurring_id=X)]
  - user: "tạm dừng recurring cầu sân"
    seq: [toggle_recurring(recurring_id=X, active=false)]
  - user: "tiếp tục recurring cầu sân"
    seq: [toggle_recurring(recurring_id=X, active=true)]
  - user: "đổi recurring cầu sân sang 8h"
    seq: [update_recurring(recurring_id=X, time=20:00)]
  - user: "xóa recurring cầu sân"
    seq: [ask("confirm xóa?"), delete_recurring(recurring_id=X)]
---

# Module Recurring

Template chi phí lặp lại theo lịch. KHÔNG tự sinh expense — `execute_recurring` mới tạo expense open.

## 2 pha rõ ràng

| Pha | Trạng thái | User nói |
|---|---|---|
| Setup | `inactive` (chưa chạy) → `active` (toggle) | "đặt lịch", "tạo recurring", "đổi", "xóa", "tạm dừng" |
| Run | expense open mới từ template | "chạy recurring", "execute recurring X" |

## Confirm rules (CRITICAL)

`create_recurring` cần đủ required: title, category, total_amount, cadence/cron, paid_by, participants.

```
NẾU thiếu required → ask clarifications (thứ mấy, giờ, tiền, ai trả, ai tham gia).
NẾU đủ required + user KHÔNG nói "Tạo đi"/"ok"/"confirm" → ask "xác nhận tạo recurring <cadence>, <amount>, payer <name>?"
NẾU đủ required + user NÓI "Tạo đi"/"ok tạo" → create_recurring(...) NGAY turn đó.
```

**Confirmation bypass:** affirmative directive ("đặt lịch mỗi tối thứ 3 19:00, 200k, Alice trả, chia đều cho X Y Z. Tạo đi.") → đủ required + có "Tạo đi" → KHÔNG hỏi thêm, gọi create_recurring luôn turn đó.

`toggle_recurring` KHÔNG cần confirm (chỉ pause/resume, dễ revert).
`delete_recurring` LUÔN confirm.
`update_recurring` KHÔNG cần confirm nếu user nói rõ field (vd "đổi sang 8h").

## Cadence syntax

| User nói | Cadence |
|---|---|
| "thứ 3 hàng tuần" | `weekly:wed` |
| "thứ 3 và thứ 6" | 2 recurring: `weekly:wed` + `weekly:fri` |
| "hàng tháng ngày 1" | `monthly:1` |
| "2 tuần 1 lần" | `biweekly` |
| "ngày 15 hàng tháng" | `monthly:15` |

Multi-cron: list các cron string. Hệ thống tự tạo N recurring.

## Time + amount

- Time: HH:MM 24h. "7h tối" → `19:00`, "8h sáng" → `08:00`.
- Amount: số nguyên VND. "200k" → `200000`, "1.2tr" → `1200000`.
- `paid_by`: nếu user nói tên → dùng luôn. KHÔNG đoán.

## `execute_recurring` semantics

Tạo 1 expense mới (status=open) từ template. KHÔNG tự `close_expense`. Sau execute:

- Báo user: "Đã tạo expense <title> từ recurring, status=open".
- Nếu user muốn QR settle luôn → conductor route `module-debt`.

## `list_recurring` filter

- Không filter → all.
- `active=true` → chỉ active.
- `active=false` → chỉ paused.
- KHÔNG hiển thị raw cron string — diễn đạt tiếng Việt "Mỗi thứ 3 lúc 19:00".

## Cross-turn

Sau `execute_recurring` + user nói "đóng luôn" / "QR settle" → conductor route `module-expense` hoặc `module-debt` với `last_cash_out_id` = expense vừa tạo.

## Quy tắc cứng

- KHÔNG gọi `create_recurring` khi THIẾU required (title, category, total_amount, cadence, paid_by, participants).
- KHÔNG nhầm "expense 1 lần" với "recurring". User nói "tạo expense cầu sân tối nay 200k" → route `module-expense`. "Đặt lịch cầu sân mỗi tối thứ 3" → route `module-recurring`.
- KHÔNG ép multi-cron ("thứ 3 + thứ 6") thành 1 recurring — tạo 2 riêng.
- KHÔNG `delete_recurring` mà không confirm.
- Confirmation bypass: user cung cấp đủ required + nói "Tạo đi"/"ok"/"confirm" → KHÔNG hỏi thêm.
- Retry cùng tool cùng args tối đa 2 lần.
