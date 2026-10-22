# Skill Architecture Derived From 30 Scenarios

**Date:** 2026-09-28 23:57
**Method:** Scan 30 scenarios → cluster by tool usage + turn shape → draft skill boundaries from clusters (not from SKILL.md history).

---

## Cluster Analysis

| Cluster | Tools | Scenarios | Turn shape |
|---|---|---|---|
| **expense-write** | validate_cash_out, create_expense, create_multi_line_expense | 02, 05, 30 | 1 turn, single-call (or auto-add + create) |
| **expense-lifecycle** | get_expense_detail, list_expenses, update_expense, update_expense_payer, close_expense, cancel_expense, delete_expense | 13, 21, 24, 29, 30 | close: confirm → execute; cancel/delete: always confirm first |
| **recurring** | create_recurring, execute_recurring, list_recurring, toggle_recurring, update_recurring, delete_recurring | 19, 23, 29 | create: clarify → confirm → create (3 turns); execute: 1 turn |
| **debt-discover** | get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, get_balance | 03, 07, 12, 22, 28 | read-only queries |
| **debt-settle** | settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, bulk_create_net_settlements, list_settlements | 04, 14, 20, 22, 26, 28, 29, 30 | chain: settle → QR/confirm OR list → QR → request_review → approve_review |
| **member** | list_members, add_member, update_member, remove_member | 01, 09, 27 | CRUD; new vs existing branch on list_members result |
| **reporting** | get_summary, get_monthly_report, get_activity_log, export_report, list_expenses (filtered) | 08, 10, 11, 30 | read-only |
| **event** | list_events, create_event, vote_on_event, amend_event, convert_event_to_expense | 06, 25 | lifecycle: list → vote → amend |
| **edge-case** | (any, with `forbid`) | 15, 16, 17, 18 | NO tool call (refusal / clarify / validation error) |

Total tools used: ~32 across 8 functional clusters. Plus 4 edge cases (no skill needed; conductor handles).

---

## Proposed Skill Layout (7 skills + conductor)

| Skill | Tools | Body budget | Hot or cold |
|---|---|---|---|
| `courtpay-conductor` | (none — routing) | 1.5 KB | hot |
| `module-expense` | validate_cash_out, create_expense, create_multi_line_expense, get_expense_detail, list_expenses, update_expense, update_expense_payer, close_expense, cancel_expense, delete_expense | 3 KB | hot |
| `module-debt` | get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, bulk_create_net_settlements, list_settlements | 3 KB | hot |
| `module-member` | list_members, add_member, update_member, remove_member | 2 KB | hot |
| `module-reporting` | get_summary, get_monthly_report, get_activity_log, export_report, list_expenses | 1.5 KB | warm |
| `module-event` | list_events, create_event, vote_on_event, amend_event, convert_event_to_expense | 1.5 KB | warm |
| `module-recurring` | create_recurring, execute_recurring, list_recurring, toggle_recurring, update_recurring, delete_recurring | 1.5 KB | warm |

**Total inlined**: ~14 KB (well under 25 KB budget). All hot + warm = inlined. No on-demand retrieval.

**Rationale for merging expense-write + expense-lifecycle**: scenarios 21, 24, 29, 30 use BOTH in same flow. Splitting forces 2 skills to share state. Merge → 1 skill with all 10 tools. Few-shot trajectories cover both paths.

**Rationale for merging debt-discover + debt-settle**: scenarios 22, 28, 29, 30 use BOTH in same flow. Merge → 14 tools but the workflow is "discover → settle → confirm" naturally linear.

**Rationale for keeping recurring separate**: scenarios 19/23/29 use recurring-specific tools. No overlap with expense module (except `execute_recurring` → creates cash_out, but that's a single delegation).

---

## Mapping Scenarios → Skills

| Scenario | Phá | Skill | must_call chain |
|---|---|---|---|
| 01 list_members | 3 | module-member | list_members |
| 02 text_bill_create_split | 1 | module-expense | validate_cash_out → add_member(?) → create_expense |
| 03 current_debt | 2 | module-debt | get_debt_pairs |
| 04 settle_confirm | 2 | module-debt | settle_all_debts → confirm_settlement |
| 05 image_bill | 1 | module-expense | validate_cash_out → create_expense (image processed by LLM) |
| 06 event_check | 5 | module-event | list_events |
| 07 get_balance_alice | 3/4 | module-member | get_balance(member_identifier=Alice) |
| 08 list_expenses_booking | 4 | module-reporting | list_expenses(category=booking) |
| 09 add_new_member | 3 | module-member | list_members(search) → add_member |
| 10 get_summary | 4 | module-reporting | get_summary |
| 11 monthly_report | 4 | module-reporting | get_monthly_report(month=YYYY-MM) |
| 12 list_pending_transfers | 2 | module-debt | list_transfers(status=pending) |
| 13 close_expense_flow | 1 | module-expense | [confirm] → close_expense |
| 14 cancel_settlement | 2 | module-debt | cancel_settlement (find pending first or list_settlements?) |
| 15 no_tool_greeting | edge | conductor | NO tool — refuse politely |
| 16 ambiguous_clarify | edge | conductor | NO tool — ask 1 question |
| 17 out_of_scope | edge | conductor | NO tool — refuse |
| 18 error_negative_amount | 1 | module-expense | NO tool — surface validation error |
| 19 recurring_create | 1 | module-recurring | [clarify cron] → create_recurring |
| 20 via_qr_settle | 2 | module-debt | list_transfers → generate_bank_transfer_qr |
| 21 full_booking_flow | 1+2 | module-expense → module-debt | create → close → settle → confirm |
| 22 settle_chain | 2+3 | module-debt → module-member | get_debt_pairs → settle → confirm → get_balance |
| 23 recurring_setup | 1 | module-recurring | [clarify] → create → list → toggle |
| 24 multi_line_bill | 1 | module-expense | create_multi_line_expense → get_expense_detail → close |
| 25 event_lifecycle | 5 | module-event | list_events → vote_on_event → amend_event |
| 26 transfer_qr_review | 2 | module-debt | list_transfers → generate_bank_transfer_qr → request_payment_review → approve_payment_review |
| 27 member_with_disambig | 3 | module-member | list_members(search) → [clarify] → add_member → get_balance |
| 28 debt_partial_status | 2 | module-debt | list_transfers(partially_paid) → get_debt_summary → settle_all_debts |
| 29 recurring_execute | 1+2 | module-recurring → module-expense → module-debt | list → execute → list_expenses → close → settle → confirm |
| 30 long_badminton_night | 1+2+3+4 | module-expense → module-member → module-expense → module-debt → module-reporting | full evening |

**Coverage**: every scenario maps to ≥1 skill. No scenario requires a missing skill.

---

## Per-Skill Frontmatter Template

For each skill, derive examples FROM passing-scenario must_call chains. Failed scenarios become anti-examples (DON'T DO).

### module-member (2 KB)

```yaml
---
name: module-member
description: CRUD thành viên + xem số dư. Use khi user nói "thêm", "xóa", "đổi tên", "số dư", "ai trong nhóm".
tools_used: [list_members, add_member, update_member, remove_member, get_balance]
examples:
  - user: "list members"
    seq: [list_members]
  - user: "thêm Eve, 0901112222"
    seq: [list_members(search=Eve), add_member(name=Eve, phone=0901112222)]   # NEW
  - user: "thêm Eve, 0909999888"
    seq: [list_members(search=Eve), update_member(member_identifier=Eve, phone=0909999888)]   # EXISTS
  - user: "thêm EVA" (cap diff)
    seq: [list_members(search=EVA), ask("Ý bạn là Eve?")]   # DISAMBIG
  - user: "số dư Bob"
    seq: [get_balance(member_identifier=Bob)]
---

# Module Member

## Pattern thêm/sửa (CRITICAL)

User says "thêm X" / "thêm X, SĐT" / "thêm X vào nhóm":
1. list_members(search=X) TRƯỚC, cùng turn.
2. Empty → add_member(name=X, phone=Y nếu có).
3. 1 fuzzy match → update_member(member=<match>, phone=Y).
4. 2+ match / cap diff → ask 1 câu "Ý bạn là `<match>`?".

CẤM update_member cho member mới. CẤM add_member cho member đã có.

## Remove
remove_member luôn hỏi trước. CẤM xóa nếu còn transfer pending/progressing/partially_paid.

## Balance
get_balance: balance>0 → "credit X", balance<0 → "nợ X", balance=0 → "hòa".
```

### module-expense (3 KB)

```yaml
---
name: module-expense
description: Tạo (1 dòng / multi-line), validate, đóng, hủy. Use khi user nói "tạo expense", "đặt sân", "đóng expense", "bill", "ảnh hóa đơn".
tools_used: [validate_cash_out, create_expense, create_multi_line_expense, get_expense_detail, list_expenses, update_expense, update_expense_payer, close_expense, cancel_expense, delete_expense]
examples:
  - user: "tạo expense 200k chia 4 alice bob cuong dung, Alice trả"
    seq: [validate_cash_out, add_member(×missing), validate_cash_out, create_expense]   # AUTO-ADD
  - user: "đóng expense cầu sân"
    seq: [list_expenses(title_search=cầu_sân), close_expense]
  - user: "hủy expense #42"
    seq: [get_expense_detail(42), [confirm], cancel_expense(42)]
  - user: "tạo expense -50,000"
    seq: []   # NO TOOL — surface validation error
---

# Module Expense

## AUTO-ADD (khi expense validate_cash_out trả missing_members)

Gọi add_member(name=X) cho từng tên thiếu TRONG CÙNG TURN. Re-validate. Tạo expense. Tất cả 1 turn.

## User-stated total (BẮT BUỘC)

Số user nói cuối cùng = total_amount. Nếu multi-line: line_items_sum phải khớp total_amount; nếu lệch → hỏi user.

## Trạng thái

open → closed (close_expense — KHÔNG tự gọi sau create) → cancelled (cancel_expense — chỉ khi closed; confirm trước).
open → deleted (delete_expense — confirm trước).

## Confirm rules

- close_expense: chỉ hỏi khi user nói chung chung ("xử lý xong"). Nếu đã rõ ("đóng expense cầu sân") → gọi ngay.
- cancel_expense: LUÔN hỏi trước (phá hủy data).
- delete_expense: LUÔN hỏi trước.
```

### module-debt (3 KB)

```yaml
---
name: module-debt
description: Khám phá nợ, settle batch, QR, xác nhận, partial/over handling. Use khi user nói "nợ", "trả", "QR", "tất toán", "xác nhận", "duyệt".
tools_used: [get_debt_pairs, get_debts, get_simplified_debts, get_debt_summary, list_transfers, get_balance, settle_all_debts, confirm_settlement, cancel_settlement, generate_bank_transfer_qr, request_payment_review, approve_payment_review, bulk_create_net_settlements, list_settlements]
examples:
  - user: "ai đang nợ tôi?"
    seq: [get_debt_pairs]
  - user: "settle hết nợ cho Alice"
    seq: [settle_all_debts(to_member_identifier=Alice), confirm_settlement(batch_id)]   # CHAIN
  - user: "tạo QR chuyển khoản cho transfer gần nhất còn nợ Alice"
    seq: [list_transfers(from_name!=me, status=pending|partially_paid), generate_bank_transfer_qr(transfer_id)]
  - user: "Bob báo đã chuyển rồi" (sau QR)
    seq: [request_payment_review(transfer_id)]
  - user: "xác nhận đã nhận"
    seq: [approve_payment_review(payment_id)]
  - user: "xác nhận" (sau settle_all_debts batch)
    seq: [confirm_settlement(batch_id)]   # từ pending_action
---

# Module Debt

## State machine transfer

pending → progressing → (partially_paid ↔ progressing) → completed. cancelled/rejected from pending|progressing.

`partially_paid` VẪN LÀ NỢ. Mọi aggregate dùng remaining_amount, KHÔNG amount.

## Chain settle (sub-flow B)

```
settle_all_debts(to_member_identifier=X)  # batch + QR data
[user pays outside]
confirm_settlement(batch_id)              # mark completed
```

Idempotent: settle_all_debts với cùng tập transfer trả batch cũ.

## Chain single QR (sub-flow C)

```
list_transfers(status=pending|partially_paid)
generate_bank_transfer_qr(transfer_id)
[user pays]
request_payment_review(transfer_id)       # pending → progressing
[receiver confirms]
approve_payment_review(payment_id)        # progressing → completed
```

## Pattern: non-recoverable error

generate_bank_transfer_qr fails với "Alice chưa liên kết tài khoản" → KHÔNG retry. Surface lỗi + hỏi user.

## Pattern: xác nhận sau QR

User nói "xác nhận" / "ok" / "xong" sau settle_all_debts batch:
1. Check execution_state.pending_action.failed_call → có batch_id → confirm_settlement(batch_id) NGAY.
2. Không có batch pending → KHÔNG tự tạo batch. Hỏi user "Bạn muốn xác nhận batch nào?".
```

### module-recurring (1.5 KB)

```yaml
---
name: module-recurring
description: Mẫu định kỳ (booking sân hàng tuần). Use khi user nói "đặt lịch", "hàng tuần", "mỗi thứ X", "recurring".
tools_used: [create_recurring, execute_recurring, list_recurring, toggle_recurring, update_recurring, delete_recurring]
examples:
  - user: "đặt lịch cầu sân mỗi tối thứ 3 lúc 7h, 200k/buổi"
    seq: [ask("confirm cron weekly:wed @ 19:00?")]   # CLARIFY
  - user: "ok tạo đi, weekly:wed lúc 19:00"
    seq: [create_recurring(cron=weekly:wed, ...)]
  - user: "liệt kê recurring active"
    seq: [list_recurring(is_active=true)]
  - user: "chạy recurring cầu sân thứ 3"
    seq: [execute_recurring(recurring_id)]
  - user: "tạm dừng recurring cầu sân"
    seq: [toggle_recurring(recurring_id)]
---

# Module Recurring

## Confirm cron pattern trước create

User mô tả lịch → KHÔNG tạo ngay. Hỏi "Confirm cron: weekly:wed @ 19:00?". Sau user OK → create.

Cron format: weekly:mon|tue|wed|thu|fri|sat|sun, monthly:1..31.

## Execute → cash_out mới

execute_recurring tạo cash_out ở open. Phải close_expense riêng để cập nhật số dư.

## Toggle

toggle_recurring: active ↔ paused.
```

### module-event (1.5 KB) — NEW

```yaml
---
name: module-event
description: Sự kiện — list, vote, sửa giờ, convert sang expense. Use khi user nói "event", "lịch đánh", "vote", "sửa giờ".
tools_used: [list_events, create_event, vote_on_event, amend_event, convert_event_to_expense]
examples:
  - user: "event tuần này có gì?"
    seq: [list_events(time_filter=this_week)]
  - user: "vote yes cho event Saturday 7pm"
    seq: [vote_on_event(event_id, choice=yes)]
  - user: "đổi event sang 8pm"
    seq: [amend_event(event_id, new_time=20:00)]
---

# Module Event

Event lifecycle: pending → confirmed → completed | cancelled.

amend_event chỉ khi pending hoặc confirmed, trước thời điểm diễn ra.

convert_event_to_expense: tạo expense từ event cost, sau khi event completed.
```

### module-reporting (1.5 KB)

```yaml
---
name: module-reporting
description: Tổng kết chi phí, báo cáo tháng, activity log, export. Use khi user nói "tổng kết", "thống kê", "báo cáo", "lịch sử", "export".
tools_used: [get_summary, get_monthly_report, get_activity_log, export_report, list_expenses]
examples:
  - user: "tổng quan chi phí tuần này"
    seq: [get_summary(time_filter=this_week)]
  - user: "báo cáo tháng 9 năm 2026"
    seq: [get_monthly_report(month=2026-09)]
  - user: "liệt kê expense booking tháng này"
    seq: [list_expenses(category=booking, month=current)]
  - user: "xem activity log 5 phút gần nhất"
    seq: [get_activity_log(since=now-5min)]
---

# Module Reporting

Read-only. Không mutation.

list_expenses ở đây dùng cho filter+report; close/cancel/delete → module-expense.
```

### courtpay-conductor (1.5 KB)

```yaml
---
name: courtpay-conductor
description: Bộ điều phối — phân tích ý định → 1 trong 5 pha → route module-skill. Apply TRƯỚC mọi request.
tools_used: []
examples:
  - user: "tạo expense 200k chia 4"
    route: pha 1 → module-expense
  - user: "ai đang nợ tôi?"
    route: pha 2 → module-debt
  - user: "thêm Eve, 0901112222"
    route: pha 3 → module-member
  - user: "tổng kết tháng này"
    route: pha 4 → module-reporting
  - user: "event tuần này có gì?"
    route: pha 5 → module-event
---

# Conductor

## 5 pha (mutually exclusive)

| Pha | Ý định | Module |
|---|---|---|
| 1. Chi tiêu | ghi, tạo, bill, đặt sân, ảnh hóa đơn | module-expense |
| 2. Công nợ | nợ, trả, QR, tất toán, xác nhận, duyệt | module-debt |
| 3. Thành viên | thêm, xóa, đổi tên, số dư | module-member |
| 4. Báo cáo | tổng kết, thống kê, export, lịch sử | module-reporting |
| 5. Event | event, vote, sửa giờ | module-event |

## Edge cases

- "hello", "thời tiết" → NO tool, polite refuse.
- "Bob 200k" (ambiguous) → NO tool, ask "ghi chi / xem báo cáo / xử lý nợ?".
- Ý rõ nhưng thiếu field → route module-skill, sub-skill tự suy ra từ profile / auto-add.

## Quy tắc cứng

- KHÔNG gọi mutation ở conductor. Chỉ route.
- KHÔNG hỏi xác nhận khi user đã rõ ý. Sub-skill tự xử lý.
- Multi-pha (vd "tạo expense rồi QR cho tôi") → xử lý tuần tự, đợi sub-skill xong mới sang pha tiếp.
```

---

## Refactor Plan (vs current state)

| Current | Proposed |
|---|---|
| 4 skills (conductor, cashout-pipeline, member-operations, debt-settlement-flow) | 7 skills (conductor + 6 modules) |
| `cashout-pipeline` = 10 tools, 9.3 KB body | `module-expense` = 10 tools, 3 KB body |
| `debt-settlement-flow` = ~15 tools, 7.9 KB body | `module-debt` = 14 tools, 3 KB body |
| `member-operations` = 4 tools + balance + reporting, 5.5 KB | split: `module-member` (4 tools) + `module-reporting` (5 tools) |
| No event skill | `module-event` = 5 tools (NEW) |
| Recurring inside `cashout-pipeline` Sub-D | `module-recurring` separate = 6 tools |
| Frontmatter: just name+description | Add tools_used, examples (few-shot from scenarios) |

**Net delta**: +3 new skills (event, reporting, recurring), 3 existing split/merged. Total size grows from ~33 KB to ~14 KB (inlined budget).

---

## Implementation Steps (case-by-case)

1. **module-member** — already updated this session (verify against scenarios 09, 27)
2. **module-expense** — derive from cashout-pipeline + add multi-line few-shot from scenario 24
3. **module-debt** — derive from debt-settlement-flow + add single-QR chain from scenario 26
4. **module-recurring** — split from cashout-pipeline Sub-D
5. **module-reporting** — split from member-operations reporting
6. **module-event** — NEW (no existing skill; gap from scenarios 06, 25)
7. **courtpay-conductor** — verify examples cover all 5 pha

Per case: write skill → rebuild → run relevant scenarios → measure pass^k → fix → re-run.

---

## What This Report Does NOT Decide

1. **Restore `skills=` with tool_call_limit=2** — separate decision. Inlining works for now (all 7 skills fit in 14 KB).
2. **Per-scenario pass^k measurement** — need to run baseline first to know current state.
3. **Tool consolidation (58 → 15 atomic)** — Manus principle, but separate work.
4. **Event MCP tools actual names** — scenario 25 expects vote_on_event, amend_event. Need to verify MCP server has these. If not, scenario 25 fails regardless of skill.

---

## Unresolved Questions

1. Scenarios 06, 25 require event module — does MCP server actually expose list_events, vote_on_event, amend_event? If not, skill alone can't pass.
2. Scenario 19 turn 1 has `must_call: []` (only turn 2 has `must_call: [create_recurring]`). Means turn 1 = clarify only, turn 2 = create. Skill must encode "create_recurring requires prior confirm" rule.
3. Scenario 27 turn 1: `must_call: [list_members]` but `must_call_in_order: false` — list_members alone is acceptable (not required to chain to add_member later). My skill's pattern (list first → then add/update) covers this.
4. Scenario 14 `cancel_settlement` — direct call, but skill should encode "list pending batches first" or accept direct cancel_pending? Need to check MCP tool signature.
5. Scenario 22 turn 4 expects `get_balance(member_identifier=Bob)` — but Bob is the debtor, not the requester. Does get_balance accept any member? Need to verify.
