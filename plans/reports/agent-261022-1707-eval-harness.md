# Eval harness for the CourtPay assistant (2026-10-22)

## What this is

A harness that runs the assistant's behaviour against the live stack,
grades it, compares it with the last accepted run, and shows what is
not covered yet. It replaces the ad-hoc scenario runner, which could
only say "16 of 30 passed" and only knew "this tool was called".

The patterns come from the installed harness skills: the eval-driven
framework (capability vs regression evals, code / model / human
graders, pass@k and pass^k, a baseline to diff against) and the
scenario-explorer (the 12 decomposition dimensions, used here as the
coverage taxonomy).

## The commands

```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d

# the corpus
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/run_harness.py run

# a slice, with more trials
... scripts/run_harness.py run --filter settle --trials 2

# save the accepted run, and diff the next one against it
... scripts/run_harness.py run --save current
... scripts/run_harness.py compare current

# what the corpus covers
... scripts/run_harness.py list
... scripts/run_harness.py coverage

# do the skill rules still match the tools?
... scripts/run_harness.py check-rules
```

## The eval format

An eval is a JSON file in `agents/scenarios/` or `agents/evals/`. It is
the old scenario format plus the metadata an eval suite needs.

| Field | Meaning |
|-------|---------|
| `dimension` | which of the 12 dimensions it covers |
| `severity` | blocker / major / minor — a broken blocker is not a broken nicety |
| `setup` | MCP calls that prepare the group before the eval runs |
| `act_as` | `owner` (default) or `member`, a non-admin with a login |
| `grader` | `code` (default), `model` (an LLM rubric) or `human` (flag for review) |
| `pass_at` | how many trials to run (pass@k / pass^k) |

A turn can assert the tool calls (`must_call`, `must_call_any`,
`forbid`, `must_have_args`), the answer (`answer_must_contain`,
`answer_must_not_contain`), the latency (`max_seconds`) and the pause
(`delay_seconds`).

Every trial starts from a freshly seeded group, because a trial
mutates it.

## What the harness found in the product

The evals were supposed to check the assistant. They found six defects
in the assistant and in the rules it follows.

### 1. The tool catalogue was never built inside the service

`available_tool_names()` called `asyncio.run()` — which raises inside a
running event loop. The catalogue was therefore always empty,
`resolve_tool_list()` passed every name through unchanged, and agno
refused the filtered tool set: *"Failed to get tools for MCPTools"*.
The agent ran with **no tools at all** and said "I have no tool for the
activity log" while `get_activity_log` was in the list.

Fixed with `resolve_tool_list_async()` (`agents/app/agent/tools/mcp_catalog.py`).

### 2. The read-only fallback listed a tool the server does not offer

`get_chat_history` is an agno-native capability, not an MCP tool. Its
presence in the fallback list broke the whole tool set for every
message the router could not place. Removed from `READ_ONLY_TOOLS`.

### 3. The sticky module re-routed a module NAME as if it were a message

When a follow-up turn carried no keyword, the router re-routed the
previous module's **name** through the keyword table. That worked only
for the modules whose name contains their own keyword ("module-member",
"module-expense") and silently left every other module with the
read-only fallback — so a debt follow-up could not settle anything.

The tools and the rules now come from the skill files
(`agents/app/agent/agui_factory.py`).

### 4. A message with an image routed as an EMPTY message

The AG-UI content parts arrive as pydantic models, not dicts, so
`_latest_user_message()` read no text. An image request therefore
routed nowhere, fell back to the read-only tools, and the assistant
could only talk *about* the receipt instead of creating the expense.

The image itself was fine all along: the model reads the receipt
correctly (250,000 VND) once the message routes to the expense module.

### 5. Seven rules called tools with parameters that do not exist

`check-rules` compares the prose of the module skills with the live
tool catalogue:

| The rule said | The tool has |
|---------------|--------------|
| `bulk_create_net_settlements(to_member=X)` | `scope` |
| `list_events(period=week)` | `status_filter` |
| `event_vote(event_id=..., vote=...)` | `event_id` |
| `get_balance(member_id=X)` | `name` |
| `list_recurring(active=...)` | `is_active` |
| `toggle_recurring(recurring_id=..., active=...)` | `recurring_id` |
| `get_monthly_report(month="YYYY-MM")` | no parameter |

Every one of those was a call the model made with a parameter the tool
does not have — a runtime failure on a real user path, invisible to a
behavioural eval. The rules are corrected, and the check is part of
the harness now.

One rule was wrong in the other direction: the expense module claimed
`create_*` takes a UUID, but `create_expense` takes **names**. Only
`close_expense` / `update_expense` / `cancel_expense` need a
`cash_out_id` from `list_expenses`.

### 6. The corpus asserted things the product does not promise

Six scenarios contradicted the rules — and contradicted *each other*:
`settle_confirm` wanted `settle_all_debts` for a batch without a QR,
`settle_chain` wanted `bulk_create_net_settlements` for a batch *with*
a QR. No rule can satisfy both, so the scenarios were the broken side.
They now follow the rules: no QR → `bulk_create_net_settlements(scope="self")`,
with QR → `settle_all_debts(to_member_identifier=X)`, then
`confirm_settlement(batch_id=...)`.

## The corpus

42 evals, 70+ turns, every dimension of the taxonomy covered:

| Dimension | Evals |
|-----------|-------|
| business-logic | 9 |
| state-transitions | 10 |
| user-types | 3 |
| input-extremes | 5 |
| authorization | 2 |
| scale | 2 |
| data-integrity | 3 |
| error-cascades | 2 |
| integration | 1 |
| compliance | 2 |
| timing | 1 |
| environment | 1 |

Twelve of them are new, and they cover what the old corpus never
touched: a guest (non-admin) member, a pause in the middle of a flow,
a message without diacritics, a prompt injection, a 300-character
message, a member that does not exist, a duplicate member, an expense
that is already closed, a group with 25 extra members, a request about
another group, and a receipt image.

## The result

| | Before the harness | After |
|---|---|---|
| Evals | 30 scenarios, 10 of them red for the wrong reason | 42 evals, every dimension covered |
| Green | 20/30 | **42/42** |
| A flake | indistinguishable from a failure | `flaky`, with pass@k reported |
| A regression | invisible | named by `compare` against the baseline |
| The rules | unchecked | checked against the live tool catalogue |
| The corpus | no idea what it missed | a coverage table per dimension |

## The fixture

The seeded group grew, because the old one could not express the flows
the rules describe:

- every member has a user row **and a bank account** — without one the
  QR settle answers "not linked" and the flow cannot be tested;
- the requester takes part in one closed expense, so it has a **pending
  debt** of its own (the old seeded transfers were created as
  `completed`, so the debt views were empty);
- a default bank config for the tenant.

## Open questions

1. **The assistant re-issues a mutation it just performed.** Adding a
   member that already exists is rejected by the backend, so no
   duplicate row appears, but the assistant retries instead of saying
   "EVA is already in the group". Worth a product ticket; the eval
   records it instead of hiding it.
2. **The grader cannot assert database state.** "No duplicate row was
   created" can only be expressed indirectly (forbid the mutation, check
   the answer). A setup/assert helper that reads the member count would
   make the data-integrity evals strict.
3. **`bulk_create_net_settlements(scope="self")` settles everything the
   requester owes**, not only what it owes to the named creditor — the
   tool has no `to_member`. "Settle hết nợ cho Alice" therefore settles
   more than the words say. Either the wording or the tool has to move.
4. **The runs are slow** (about 15 minutes for the whole corpus). The
   evals are sequential because they share one model and one database.
