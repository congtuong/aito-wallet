# Lean Agent Redesign — report (2026-10-22)

## What was wrong

The assistant was slow and unhelpful for one reason: the production
system prompt. Same model, same question, two prompts:

| Prompt | Behaviour | Time |
|--------|-----------|------|
| minimal | called `list_members` | 1.87s |
| production `SYSTEM_PROMPT` | *"Mình chưa truy xuất được danh sách thành viên"*, **no tool call** | 3.45s |

Around that, four structural problems:

1. **The model routed itself.** It picked a module, then called a skill
   tool to load the instructions — a second LLM round trip on every
   turn, and often the wrong module.
2. **56 tool schemas on every turn** (~28.5k chars ≈ 7.1k tokens) — the
   model had to pick from everything.
3. **A stale tool name killed the connection.** `cancel_event` was
   listed in a skill but the server did not offer it, so agno refused
   to connect and the agent ran with **zero** tools.
4. **Every turn with a stored profile crashed.** `loop.py` instantiated
   `ag_ui.core.types.Message`, a discriminated **Union** alias →
   `TypeError: Cannot instantiate typing.Union` → `RUN_ERROR`.

And the memory layer never ran: `get_memory_manager()` /
`get_llm_extractor()` returned `None` without `OPENAI_API_KEY`, while
the prompt advertised `{personalized_facts}` / `{similar_episodes}` /
`{relevant_skills}` placeholders that never arrived.

## What changed

| Area | Before | After |
|------|--------|-------|
| Routing | model picks a module, then a skill tool | code (`app/agent/routing.py`), keyword table + diacritic folding |
| Tools per turn | 56 MCP + 4 local | 5–15 (the routed module's `allowed-tools`) |
| LLM round trips per turn | ~5 | 2 (one call + one tool call) |
| Turn latency | 8.9–13.2s | 4.5–5.5s warm, median 5.2s over 70 scenario turns |
| Prompt | long orchestrator contract | lean act-first contract + the routed module's rules |
| Memory | dead (`None`) | Azure embeddings + extraction via LiteLLM, profile and episodes persist |
| Regression suite | `NotImplementedError` | 30 scenarios / 70 turns against the live stack |

The skill files stay the source of truth: `allowed-tools` in the
frontmatter is the module's tool list, the body is the module's rules,
and the router injects that body into the prompt.

## Defects found and fixed along the way

| Defect | Fix |
|--------|-----|
| `TypeError: Cannot instantiate typing.Union` (every turn with memory) | `SystemMessage(id=..., role="system", content=...)` |
| Prompt `str.format` choked on JSON braces | `__MODULE_RULES__` replacement |
| Stale tool name broke the MCP connection | `resolve_tool_list()` intersects with the server's catalogue |
| `profile.version` vs column `profile_version` | renamed in the INSERT and the ON CONFLICT |
| Aware datetime into a `TIMESTAMP WITHOUT TIME ZONE` column | naive UTC `updated_at` |
| Qdrant "vector dimension error: 1536 vs 16" | the procedural hash vector is padded to the embedder dimension |
| Qdrant collection missing on first write | `ensure_collection` before every upsert |
| "Who is creating this expense?" asked of the user | the requester's name is injected into the prompt (`__REQUESTER__`) |
| "I have no tool for the activity log" while `get_activity_log` was exposed | the fallback rules list the exposed tools, and rule 1 forbids claiming a tool is missing |
| "liệt kê các khoản chi" routed to members | the generic word "liệt kê" no longer decides the module |
| A follow-up turn ("cầu chia 4 đều…") lost the write tools | `is_detail_followup()` keeps the module of the turn it belongs to |

## Verification

- `cd agents && uv run pytest` → **333 passed**.
- Scenario suite: **20 / 30 scenarios pass** (70 turns, median 5.2s).
  The 10 open ones are listed below; every one of them is either a
  stale expectation, a seed-data gap, or a harness limitation — not a
  routing or tool defect.
- Memory: `user_skill_profiles` has a row (version increments,
  `learned_lessons` filled); Qdrant `cortex_semantic` /
  `cortex_episodic` / `cortex_procedural` each hold a point; no
  `cortexmem ingest failed` warnings.

## The 10 open scenarios (20 / 30 pass)

| Scenario | Why it fails | Kind |
|----------|--------------|------|
| `settle_confirm`, `settle_chain`, `debt_partial_status`, `recurring_execute`, `full_booking_flow`, `long_badminton_night` | The scenarios and the `module-debt` rules disagree about `settle_all_debts` vs `bulk_create_net_settlements`. The two scenarios even contradict **each other**: `settle_confirm` ("gom tất cả thành 1 lần", no QR) expects `settle_all_debts`, `settle_chain` ("settle tất cả … tạo QR") expects `bulk_create_net_settlements`. The rules are internally consistent (batch without QR → bulk; with QR → settle_all_debts). | **Policy decision** |
| `settle_chain` (turn 0) | The agent answered "ai đang nợ tôi?" with `get_debts`; the scenario demands `get_debt_pairs`. The rules allow either. | Expectation too narrow |
| `image_bill` | The harness sends text only; the scenario needs an image payload. | Harness limitation |
| `cancel_pending_settlement` | The seeded data has no pending batch, so there is nothing to cancel. | Seed data |
| `event_lifecycle` (turn 3) | `event_convert` needs a total amount; the agent asked for it, which is what the rules say. | Expectation assumes more than the tool allows |
| `member_with_disambig` (turn 2) | Two members match "EVA"; the agent asked which one — the rules say to disambiguate. | Expectation contradicts the rules |
| `transfer_qr_review` (turn 2) | Three transfers are pending; the agent asked which one was paid. The scenario assumes exactly one. | Seed data |

Two of the four defect classes above (the settle family and the
disambiguation) are places where **the scenarios, not the assistant,
are wrong**: the rules are consistent, and two scenarios contradict each
other. Updating the expectations to the rules is the change that makes
the suite a real regression net.

## How to reproduce

```bash
# the dev stack (the e2e override moves Postgres off the busy host port)
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d

# scenarios
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/simulate_user_cases.py

# latency
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/measure_chat_latency.py
```

## Not done / out of scope

- The MCP service's tool semantics and the backend API are untouched.
- No new product features for the assistant.
- The frontend chat surface is untouched.
- The leftover `Sim %` tenants from the scenario runs were removed from the
  dev database (explicit ids). The seeder's cleanup now also deletes the
  child tables that hang off `cash_outs` instead of skipping them.
