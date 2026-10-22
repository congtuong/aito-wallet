---
title: "Phase 03 — The corpus: coverage and honest expectations"
status: done
---

# Phase 03 — The corpus: coverage and honest expectations

## Context

Two problems with the corpus as it was:

1. **Holes.** The evals covered what someone thought of on the day.
   There was nothing for a guest, nothing for a non-admin, nothing for
   a paused conversation, nothing for a hostile input, and nothing for
   a group with many members.
2. **Dishonest expectations.** Six scenarios asserted behaviour that
   contradicts the product rules — and contradicted each other:
   `settle_confirm` wanted `settle_all_debts` for a batch without a QR,
   `settle_chain` wanted `bulk_create_net_settlements` for a batch
   *with* a QR. No rule can satisfy both, so the scenarios were the
   broken side.

## Requirements

- Every eval states the dimension it covers and how much it matters.
- Every expectation is true for the product as the rules describe it.
  The rules win; the expectations follow.
- The dimensions that had no coverage get evals.

## What changed

| Change | Detail |
|--------|--------|
| The settle family | The scenarios now follow the rules: no QR → `bulk_create_net_settlements(scope="self")`, with QR → `settle_all_debts(to_member_identifier=X)`, then `confirm_settlement(batch_id=...)`. |
| `cancel_settlement` | The group had no pending batch, so the eval now sets one up (`setup: [{"tool": "settle_tenant"}]`) before cancelling it. |
| `event_lifecycle` | `event_convert` needs a total amount, and the rules say to ask when it is missing — so the eval now forbids the call and expects the question. |
| `member_with_disambig` | Two members match "EVA" and the rules say to ask — the eval now forbids `add_member` on that turn. |
| `get_debt_pairs` | The rules allow `get_debt_pairs` **or** `get_debts`; the eval now says `must_call_any`. |
| New evals | 12 evals for the uncovered dimensions: environment (no diacritics), timing (a confirmation after a pause), authorization (a non-admin member), user types, input extremes (a long message, a prompt injection), error cascades (a member that does not exist), data integrity (a duplicate member, an already closed expense), scale (25 extra members), compliance (a cross-group request). |

## The bugs the harness found in the product

The evals did not only check the assistant; they exposed four defects
that no amount of reading had found:

| Defect | Effect | Fix |
|--------|--------|-----|
| The tool catalogue was fetched with `asyncio.run()` inside the running service | The catalogue was always empty, so a stale tool name took the whole MCP connection down: the agent ran with **no tools at all** and answered "I have no tool for the activity log" | `resolve_tool_list_async()` — the catalogue is awaited inside the loop (`agents/app/agent/tools/mcp_catalog.py`) |
| The read-only fallback listed `get_chat_history`, which is not an MCP tool | agno refused the filtered tool set, so every message the router could not place ran without tools | The name is gone from `READ_ONLY_TOOLS` |
| The sticky module re-routed the module NAME as if it were a message | It only worked for the modules whose name contains their own keyword ("module-member", "module-expense"); every other module kept the read-only fallback, so a follow-up turn could not write | The tools and the rules come from the skill files now (`agents/app/agent/agui_factory.py`) |
| A message with an image routed as an EMPTY message | The parts arrive as pydantic models, not dicts, so the router read no text; the image request fell back to the read-only tools and the assistant could only talk about the receipt | `_latest_user_message()` reads the parts of a multimodal content list |

And a follow-up turn that the router could not place now keeps the
module of the turn it belongs to, so "cầu chia đều cho Alice, Bob…"
still has the expense tools.

## The rules were wrong too

The static rules check (`check-rules`) compared the prose of the module
skills with the tool catalogue and found **seven** calls whose
parameters do not exist:

| Rule said | The tool has |
|-----------|--------------|
| `bulk_create_net_settlements(to_member=X)` | `scope` |
| `list_events(period=week)` | `status_filter` |
| `event_vote(event_id=..., vote=...)` | `event_id` |
| `get_balance(member_id=X)` | `name` |
| `list_recurring(active=...)` | `is_active` |
| `toggle_recurring(recurring_id=..., active=...)` | `recurring_id` |
| `get_monthly_report(month="YYYY-MM")` | no parameter |
| `request/approve/reject_payment_review(payment_id=...)` | `payment_id` (unchanged — the first reading of the catalogue was stale) |

Every one of those was a call the model made with a parameter the tool
does not have — a runtime failure on a real user path, invisible to a
behavioural eval. The rules are corrected, and the check is now part of
the harness so it cannot drift again.

One more rule was wrong in the other direction: the expense module said
`create_*` takes a UUID, but `create_expense` takes **names**
(`created_by_name`, `paid_by_name`, `participant_names`). Only
`close_expense` / `update_expense` / `cancel_expense` / `delete_expense`
need a `cash_out_id` from `list_expenses`. The rules now say so, which
also removes a pointless `list_members` call from every create.

## Validation

- `uv run python scripts/run_harness.py check-rules` → 0 issues.
- `uv run python scripts/run_harness.py coverage` → every dimension has
  evals.

## Risk / rollback

The fixture grew debts of the requester (Sim Owner owes Alice and Bob),
so the settle flows have something to settle. A scenario that depended
on the old, empty fixture would now behave differently — that is the
point, but it means the corpus has to be re-baselined.
