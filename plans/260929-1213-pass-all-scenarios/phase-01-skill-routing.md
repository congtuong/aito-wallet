# Phase 01 — Skill routing fixes

## Outcome

The 4 wrong-tool failures (settle_confirm, cancel_pending_settlement, debt_partial_status, ambiguous_clarify) pass. Skills map user phrases to the exact tool the scenario expects.

## Root cause per failure

| Scenario | User phrase | Expected tool | Currently called | Why |
|---|---|---|---|---|
| settle_confirm T0 | "settle hết nợ cho Alice, gom tất cả thành 1 lần" | `bulk_create_net_settlements` | `list_settlements` | Skill body has both options; LLM defaults to "look first" |
| cancel_pending_settlement | "huỷ batch settlement pending gần nhất" | `cancel_settlement` | `list_settlements` x2 | Skill doesn't say "list_settlements TRƯỚC, cancel_settlement NGAY TRONG CÙNG turn" |
| debt_partial_status T3 | "settle hết transfer partially_paid đó" | `settle_all_debts` | `list_transfers` | LLM keeps polling for transfer detail |
| ambiguous_clarify | ambiguous fragment | (no tool) | `settle_all_debts` | LLM treats any debt word as action |

## Files to modify

- `agents/app/agent/skills/module-debt/SKILL.md` — direct routing for "settle hết nợ + gom 1 lần" → bulk_create; "huỷ batch" → list_settlements → cancel_settlement IN SAME TURN; "settle hết transfer X" → settle_all_debts DIRECT
- `agents/app/agent/skills/module-recurring/SKILL.md` — chain rule: list_recurring + execute_recurring + close_expense + settle_all_debts + confirm_settlement all in sequence when user says "chạy recurring rồi đóng rồi settle"
- `agents/app/agent/prompts.py` — under "Quy trình bắt buộc mỗi lượt" add step 1.5: "Nếu user message mơ hồ / không match trigger nào / có thể hiểu nhiều cách → TEXT hỏi 1 câu ngắn, KHÔNG gọi tool"

## Implementation

1. `module-debt/SKILL.md`:
   ```
   ## Direct routing (NO explore trước)
   - "settle hết nợ cho X, gom tất cả thành 1 lần" → `bulk_create_net_settlements(to_member=X)` DIRECT trong turn đầu. KHÔNG list_settlements trước.
   - "settle hết transfer partially_paid X" → `settle_all_debts(...)` DIRECT. KHÔNG list_transfers trước.
   - "huỷ batch settlement pending gần nhất" → `list_settlements(status=pending)` + `cancel_settlement(batch_id=<id>)` TRONG CÙNG turn. LƯU batch_id.
   - "xác nhận batch" / "ok xác nhận" → `confirm_settlement(batch_id=last_batch_id)` NGAY.
   ```
2. `module-recurring/SKILL.md`:
   ```
   ## Chain "chạy recurring rồi đóng rồi settle"
   Khi user yêu cầu full chain (multi-turn, mỗi turn 1 step):
   - turn "chạy recurring" → `execute_recurring(recurring_id=last)`
   - turn "đóng expense vừa tạo" → `close_expense(cash_out_id=last)`
   - turn "settle" → `settle_all_debts(...)` hoặc `bulk_create_net_settlements(...)`
   - turn "xác nhận" → `confirm_settlement(batch_id=last)`
   MỖI turn dùng `execution_state` để lấy `last_*_id`. KHÔNG list lại.
   ```
3. `prompts.py` add after step 1:
   ```
   1.5. **Mơ hồ / nhiều cách hiểu** → TEXT hỏi 1 câu ngắn, KHÔNG gọi tool. Ví dụ: "Bob 200k", "trả nợ", "thì", "thế" → KHÔNG route tới module-skill nào. Hỏi "Bạn muốn tạo expense, settle, hay gì khác?".
   ```

## Verify

- `cd agents && .venv/bin/python -u -m scripts.simulate_user_cases --filter settle_confirm,cancel_pending_settlement,debt_partial_status,ambiguous_clarify` shows 4/4 pass.
- Re-run full 30-scenario smoke, target: at least 23/30 (3 more passes from the 19 baseline).

## Rollback

Revert the 3 files. Skills and prompts are independent of other phases.
