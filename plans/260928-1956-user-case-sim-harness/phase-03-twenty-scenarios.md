---
phase: 03
title: Twenty scenarios
status: pending
---

# Phase 03 — Twenty scenarios

## Outcome

20 scenarios authored covering the flows the user listed. Each is a YAML file under `agents/scenarios/`. Schema-valid. Runnable. Reasonable first-pass expectation set.

## Files

### Modify

None.

### Create

| File | Case |
|---|---|
| `agents/scenarios/01_list_members.yaml` | (carried from phase 02) |
| `agents/scenarios/02_text_bill_create_split.yaml` | text-only: "tạo expense 200k cầu sân, chia 4 Alice/Bob/Cuong/Dung" |
| `agents/scenarios/03_picture_bill_create_split.yaml` | image input: `scripts/test_receipt.png` + "create expense from image" |
| `agents/scenarios/04_current_debt.yaml` | "tôi đang nợ ai bao nhiêu?" |
| `agents/scenarios/05_current_receivable.yaml` | "ai đang nợ tôi bao nhiêu?" |
| `agents/scenarios/06_settle_all_debts_flow.yaml` | multi-turn: "settle hết nợ cho Alice" → confirm |
| `agents/scenarios/07_settle_specific_debt.yaml` | "trả 50k cho Bob qua MB" |
| `agents/scenarios/08_create_event.yaml` | "tạo event Saturday 7pm, 4 người" |
| `agents/scenarios/09_check_event.yaml` | "event tuần này có gì?" |
| `agents/scenarios/10_vote_on_event.yaml` | multi-turn: vote yes/no on proposed time |
| `agents/scenarios/11_create_expense_missing_member.yaml` | "tạo expense 100k Cuong ơi" — Cuong not in tenant; expect member creation or prompt |
| `agents/scenarios/12_split_with_uneven_share.yaml` | "100k, Alice trả gấp đôi, chia 3" |
| `agents/scenarios/13_qr_transfer_request.yaml` | "QR 200k từ ACB" |
| `agents/scenarios/14_text_only_recap.yaml` | "tuần này tổng kết" |
| `agents/scenarios/15_query_history.yaml` | "3 expense gần nhất" |
| `agents/scenarios/16_misspelled_tool_query.yaml` | settle ambiguity: "trả nợ" (no member) → clarify flow |
| `agents/scenarios/17_image_with_text_overlay.yaml` | picture + "tổng 300k chia 4" |
| `agents/scenarios/18_amend_event.yaml` | "đổi event sang 8pm" |
| `agents/scenarios/19_member_listing_then_add.yaml` | multi-turn: "ai trong nhóm" → "thêm Eve" |
| `agents/scenarios/20_error_recovery.yaml` | "create expense -50" — validation fail; recovery path |

## Tasks

1. **Author each YAML** following phase 01 schema. Use small `must_call` sets (1-3 tools) to keep assertions non-brittle.
2. **Picture-bill cases** reference `scripts/test_receipt.png` — runner loads image bytes; `prepare_chat_run` accepts `images=[...]`.
3. **Multi-turn cases** use multiple `Turn` entries; runner accumulates tools across turns into one trace, asserts per turn.
4. **Run all 20**: `uv run python scripts/simulate_user_cases.py --filter all`. Expect 12-17 pass first run; expect 3-8 fail with diagnostic diffs.
5. **Tag the failures**: each FAIL row gets a `NOTES` annotation pointing to the agent weak spot (wrong tool, missed tool, wrong order). Aggregate into `agents/docs/eval/sim-run-260928.md`.

## Acceptance

- 20 YAML files in `agents/scenarios/`.
- `tests/test_scenarios_schema.py` loads all 20 → schema-valid.
- `simulate_user_cases.py --filter all` runs all 20 end-to-end.
- Per-scenario report file with pass/fail + diff (human-readable).

## Failure handling

- Brittle passes: scenario author must re-look. If ≥ 30% scenarios fail, do NOT fix scenarios to match agent — fix the SKILL.md / tool wiring instead. Trigger = route to `/ak-fix` for agent-layer repair.

## Commands

```bash
cd agents
uv run python scripts/simulate_user_cases.py --filter all 2>&1 | tee /tmp/sim-260928.log
uv run pytest tests/test_scenarios_schema.py -v --no-cov
```

## Stop condition

20 scenarios load + run. First-pass report generated. No schema errors.
