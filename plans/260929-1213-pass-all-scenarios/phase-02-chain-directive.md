# Phase 02 — Chain directive in SYSTEM_PROMPT

## Outcome

The 4 chain-break failures (settle_chain, full_booking_flow, recurring_execute, long_badminton_night) pass. LLM chains confirm/close/settle tools in same turn when plan requires.

## Root cause

LLM ends turn after the first tool succeeds. Pattern:
- settle_all_debts → response → LLM says "QR payload: ..." → exits turn. Should also call `confirm_settlement` next turn.
- create_expense → response → LLM says "Đã tạo expense X" → exits. Should chain `close_expense` next turn when user said "đóng luôn".
- execute_recurring → response → LLM exits. Should chain `close_expense` → `settle_all_debts` → `confirm_settlement`.

Cause: LLM treats "ok đóng luôn" / "xác nhận" / "settle luôn" as a single confirmation but doesn't realize it must call the next action tool in the same turn.

## Files to modify

- `agents/app/agent/prompts.py` — add a CRITICAL block to SYSTEM_PROMPT that hammers the chain rule.

## Implementation

In `prompts.py` SYSTEM_PROMPT, add a new section after "## Quy trình bắt buộc mỗi lượt":

```
## CHAIN CRITICAL (NO skip)
Sau khi user xác nhận 1 step (câu "ok X" / "xác nhận" / "đóng luôn" / "settle luôn" / "Tạo đi"):
- Nếu pending plan có step kế tiếp (vd: settle_all_debts → confirm_settlement, create_expense → close_expense) → gọi tool kế tiếp NGAY TRONG CÙNG turn.
- KHÔNG kết thúc turn sau tool tạo state. KHÔNG chờ user nói "xác nhận" lần 2.
- Ví dụ: user nói "xác nhận" + pending plan có step "confirm_settlement(batch_id=X)" → gọi `confirm_settlement(batch_id=X)` NGAY, trả lời ngắn, kết thúc turn.
```

## Verify

- Run smoke `--filter settle_chain,full_booking_flow,recurring_execute,long_badminton_night` → 4/4 pass.
- Full 30-scenario → at least 26/30 (4 more passes on top of phase 1).

## Rollback

Remove the new section. Other phases unaffected.
