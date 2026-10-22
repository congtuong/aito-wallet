# Explore Survey — Eval / Agent-Simulation Harness in `badminton_management`

Raw read-only findings. Repo root: `/media/congtuong/D/personal/badminton_management/`.

---

## 1. Eval harness

No dedicated `tests/e2e/`, `tests/scenarios/`, `scripts/evals/`, or `scripts/simulate_*` directory exists in this repo.

Pytest markers used: only `@pytest.mark.asyncio`. No `scenario`, `eval`, `simulate`, `golden`, or `trajectory` markers. No custom markers are registered in any `pytest.ini` / `pyproject.toml`. (`backend/pytest.ini` only declares `testpaths = tests`.)

Files containing the literal words "scenario", "eval", "simulate", "trajectory", or "golden" (excluding `.venv`, `.omc`, `node_modules`, `__pycache__`):

- `/media/congtuong/D/personal/badminton_management/agents/tests/test_execution_e2e.py` — does NOT actually contain any of those words; the prior fuzzy hit was a name match on `e2e`. Real e2e tests live here.
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/execution/loop.py` — identifier/comment containing "scenario".
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/memory/scheduler.py` — log string `trajectory_merges` (line 170).
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/courtpay-conductor/SKILL.md` — describes `kind=trajectory` notes (line 20).
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/debt-settlement-flow/SKILL.md` — describes trajectory awareness (line 16).
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/note_evolution.py` — `cluster_trajectories` (line 511), header `# ---- trajectory clustering (Phase E.4) ----`.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/profile_store.py` — `NoteKind` literal `"pattern"` comment "(proven trajectory)" (line 38).

There is NO dedicated eval/scenario/golden-fixture framework. Closest existing patterns:

- `agents/scripts/test_real_agent.py` — manual integration driver (run with `docker compose exec agents uv run python scripts/test_real_agent.py`). Not pytest, not parameterised.
- `agents/tests/test_execution_e2e.py` — 3 `@pytest.mark.asyncio` e2e tests:
  - `test_execution_state_survives_confirm_resume_then_clears` (line 33)
  - `test_mock_conversation_missing_member_approval_flow` (line 76)
  - `test_prepare_agent_run_does_not_treat_old_confirmation_as_new_pending_prompt` (line 141)
- `mcp/tests/test_settlement_tools.py`, `test_expense_tools.py`, `test_transfer_tools.py`, `test_payment_tools.py` — plain pytest against MCP tool functions.
- `agents/tests/test_reflection_cortexmem_notes.py` — direct `UserSkillProfile` mutation tests (cortexmem-only, no LLM).

---

## 2. Agent skill surface

Path: `/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/`

Four skill directories. Each contains exactly one `SKILL.md` (no other files). First 5 lines of each:

`/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/cashout-pipeline/SKILL.md`:
```
---
name: cashout-pipeline
description: Toàn bộ vòng đời khoản chi — từ ảnh/text thành draft, validate, tạo, đóng, sinh transfer; kèm mẫu định kỳ. Dùng khi user muốn ghi nhận chi phí mới.
---

# Cashout Pipeline — Vòng Đời Khoản Chi
```

`/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/courtpay-conductor/SKILL.md`:
```
---
name: courtpay-conductor
description: Master routing skill for CourtPay. Phân tích ý định người dùng, dẫn dắt qua các pha, chuyển sang đúng sub-skill. Dùng skill này TRƯỚC MỌI yêu cầu tài chính nhóm.
---

# CourtPay Conductor — Bộ Điều Phối Chính
```

`/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/debt-settlement-flow/SKILL.md`:
```
---
name: debt-settlement-flow
description: Toàn bộ luồng công nợ — khám phá, tạo batch, QR, xác nhận, bao gồm cả trả góp/trả thừa/tất toán ròng. Dùng khi user nhắc tới nợ, trả, chuyển khoản, QR.
---

# Debt & Settlement Flow — Luồng Công Nợ
```

`/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/member-operations/SKILL.md`:
```
---
name: member-operations
description: CRUD thành viên, truy vấn số dư, top-up credit, báo cáo (summary / monthly / activity log). Dùng khi user nhắc tới member, số dư, hoặc báo cáo.
---

# Member & Reporting Operations
```

---

## 3. Tool inventory

`/media/congtuong/D/personal/badminton_management/agents/app/agent/tools/` does NOT exist as a directory. Tools live one level up at `/media/congtuong/D/personal/badminton_management/agents/app/tools/`.

There is no `@tool` decorator anywhere in `agents/app` or `agents/cortexmem`. Tools are defined via Agno's `Toolkit` base class only.

Files under `/media/congtuong/D/personal/badminton_management/agents/app/tools/`:
- `__init__.py` — empty.
- `telegram_qr.py` — defines `class TelegramQRTools(Toolkit)` (line 18). Registers one method on the toolkit:
  - `send_bank_qr(emv_payload: str, bank_name: str, account_number: str, account_name: str, amount: str, transfer_content: str) -> str`

Toolkits additionally registered with the agent via `/media/congtuong/D/personal/badminton_management/agents/app/agent/factory.py:128-140`:
- `from agno.tools.mcp import MCPTools` — wraps the MCP server (tenant-isolated HTTP).
- `from agno.tools.telegram import TelegramTools` — Telegram-side tools (only when `telegram_chat_id` is set).
- `TelegramQRTools` — local custom toolkit (above).

No `@tool`-decorated function exists anywhere under `app/agent/`.

---

## 4. Settlement tool variants

There is no `cortexmem/tools/` directory. The `cortexmem/` package has no tool-exposed functions; it provides memory/profile helpers used by hooks (reflection / interceptor) and SKILL-driven prompt context, not exposed to the LLM as tools.

Settlement tool variants live in `/media/congtuong/D/personal/badminton_management/mcp/app/tools/settlement_tools.py` (executed via the MCP server, not cortexmem). Full function signatures:

- `async def get_debt_pairs(db: AsyncSession, tenant_id: str) -> dict:` (line 19)
- `async def settle_all_debts(db: AsyncSession, tenant_id: str, to_member_identifier: str, bank_config_id: str | None = None) -> dict:` (line 62)
- `async def confirm_settlement(db: AsyncSession, tenant_id: str, batch_id: str) -> dict:` (line 188)
- `async def cancel_settlement(db: AsyncSession, tenant_id: str, batch_id: str, requester_member_id: str | None = None) -> dict:` (line 255)
- `async def list_settlements(db: AsyncSession, tenant_id: str, status: str | None = None) -> dict:` (line 290)
- `async def get_simplified_debts(db: AsyncSession, tenant_id: str) -> dict:` (line 440)
- `async def bulk_create_net_settlements(db: AsyncSession, tenant_id: str, scope: str, bank_config_id: str | None = None, requester_member_id: str | None = None) -> dict:` (line 506)
- helpers (underscore-prefixed, not exposed): `_resolve_member` (line 331), `_get_pending_transfers` (line 356), `_find_pending_batch` (line 377), `_resolve_bank_details` (line 393), `_create_net_settlement` (line 594), `format_vnd` (line 693).

The same five `settle_all_debts`, `confirm_settlement`, `cancel_settlement`, `list_settlements`, `bulk_create_net_settlements` are also declared as FastAPI routes in `/media/congtuong/D/personal/badminton_management/mcp/app/main.py` at lines 1214, 1246, 1267, 1289, 1325.

Mirror HTTP routes (non-MCP):
- `/media/congtuong/D/personal/badminton_management/backend/app/routers/settlements.py:136` — `async def list_settlements(...)`.
- `/media/congtuong/D/personal/badminton_management/backend/app/routers/settlements.py:278` — `async def confirm_settlement(...)`.
- `/media/congtuong/D/personal/badminton_management/backend/app/services/settlements/service.py:631` — `async def bulk_create_net_settlements(...)` inside a service class.

References naming the same tool set in the agent layer (string-literal, not function defs):
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/execution/planner.py:35-36` lists `"settle_all_debts", "bulk_create_net_settlements", "list_settlements", "confirm_settlement", "cancel_settlement"` in `BLOCKED_*` / `READ_ONLY_*` classifier sets.
- `/media/congtuong/D/personal/badminton_management/agents/app/agent/execution/reflection.py:164-165` lists `"settle_all_debts", "confirm_settlement"` in the auto-settle reflection patch set.

---

## 5. Existing test fixtures for agent

Only ONE `conftest.py` exists at the agents level: `/media/congtuong/D/personal/badminton_management/agents/tests/conftest.py`. There is no `agents/tests/agent/conftest.py`. There is also `/media/congtuong/D/personal/badminton_management/mcp/tests/conftest.py`.

Fixtures defined in `/media/congtuong/D/personal/badminton_management/agents/tests/conftest.py`:

- `event_loop(scope="session")` (line 67) — asyncio loop.
- `setup_db(autouse=True, pytest_asyncio)` (line 74) — rewrites model columns (Uuid → CHAR(32), JSON → Text) for SQLite, creates/drops schema on `sqlite+aiosqlite:///:memory:`, and patches `app.database.engine` + `app.database.async_session_maker` so routers use the same in-memory engine.
- `db_session` (line 104) — yields a `TestSession`.
- `tenant_id()` (line 110) — `uuid.uuid4()`.
- `member_id()` (line 116) — `uuid.uuid4()`.
- `user_id()` (line 122) — `uuid.uuid4()`.
- `mock_db_session()` (line 128) — `AsyncMock(spec=AsyncSession)`.
- `mock_agent()` (line 134) — `MagicMock` whose `agent.run` is `AsyncMock(return_value="Test response")`. NOTE: this is a generic `MagicMock`, NOT a real `Agent` instance.
- `mock_mcp_tools()` (line 142) — bare `MagicMock`.
- `make_uuid()` (line 149) — helper, not a fixture.

Nothing in this `conftest.py` creates a real `Agent` instance, mocks `memory_manager` or `profile_store`, or seeds `UserSkillProfile`.

`UserSkillProfile` is only constructed directly (no fixture) in `/media/congtuong/D/personal/badminton_management/agents/tests/test_reflection_cortexmem_notes.py` at lines 48, 68, 89, 98, 111, 129, 143, 162, 181, 189, 204 (twelve sites).

No fixture anywhere in `agents/tests/` references `memory_manager`, `profile_store`, or `get_memory_manager()`.

---

## 6. Skills loader (factory.py)

`/media/congtuong/D/personal/badminton_management/agents/app/agent/factory.py` lines 122-126:
```python
    # Load Agno Skills from local directory
    skills_path = os.path.join(os.path.dirname(__file__), "skills")
    logger.info(f"Loading skills from {skills_path}")
    skills = Skills(loaders=[LocalSkills(skills_path)])
    logger.info(f"Skills loaded: {skills}")
```

Imports (line 14):
```python
from agno.skills import Skills, LocalSkills
```

Skills are then attached at line 151 inside `Agent(...)`:
```python
        skills=skills,
```

`skills_path` resolves to `/media/congtuong/D/personal/badminton_management/agents/app/agent/skills/`. `LocalSkills` is Agno's filesystem loader; it picks up every `SKILL.md` under the directory (the four files listed in section 2). Frontmatter (`name`, `description`) is parsed by Agno's loader; body markdown becomes the skill body.

---

## 7. Cortexmem tool surface

There is NO `@tool` decorator, no `Toolkit` subclass, and no `tool()` factory call in any file under `/media/congtuong/D/personal/badminton_management/agents/cortexmem/`. Cortexmem has no LLM-callable tools.

Per-file summary (all paths absolute):

- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/anomaly.py` — anomaly detection; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/base.py` — base types; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/decay.py` — decay profiles; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/dream.py` — dream/nightly consolidation; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/engram.py` — memory engram; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/ghost.py` — ghost-note handling; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/llm_extract.py` — LLM-based attribute extraction; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/manager.py` — `MemoryManager` orchestration; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/note_evolution.py` — note merging/evolution; public function `cluster_trajectories` (line 511) is internal clustering, not a tool.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/profile_store.py` — `UserSkillProfile` + `MemoryNote` models; `upsert_note` defined here.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/profile_store_pg.py` — Postgres JSONB backend; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/retriever.py` — retrieval; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/skill_extractor.py` — skill/note extraction; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/embedders/openai.py` — OpenAI embedder; no tool decoration.
- `/media/congtuong/D/personal/badminton_management/agents/cortexmem/stores/qdrant.py` — Qdrant vector store; no tool decoration.

Cortexmem's interaction with the agent is exclusively via:
- `app.agent.factory._attach_memory_context` (`/media/congtuong/D/personal/badminton_management/agents/app/agent/factory.py:30-65`) — injects `memory_manager`, `profile_store`, `llm_extractor` into `agent.context`.
- Hooks: `intercept_tool_result` (`app.agent.execution.interceptor`) and `reflect_on_run` (`app.agent.execution.reflection`) read/write the profile.
- Reflection scheduler (`/media/congtuong/D/personal/badminton_management/agents/app/agent/memory/scheduler.py`) mutates `UserSkillProfile` over time.
- Skill frontmatter / system prompt references "trajectory" / "pattern" note kinds but no cortexmem function is exposed as a tool.

The LLM-side "tool" surface in this agent is therefore: MCP tools (delegated to `mcp/app/main.py`), `TelegramTools`, `TelegramQRTools.send_bank_qr`, plus Agno Learning's auto-injected memory-save tools (from `learning=True, learning_mode="agentic"` in `factory.py` lines 162-163).

---

## Unresolved Questions

- Where should the eval/scenario framework live? Candidates: `agents/scripts/evals/`, `agents/tests/scenarios/`, or a new `agents/evals/` package. No precedent.
- Are "scenario" tests expected to invoke `create_agent()` end-to-end with a real LLM, or stub the LLM at the `MCPTools` boundary?
- Should scenario fixtures inherit the SQLite engine swap from `agents/tests/conftest.py`, or target Postgres + Qdrant directly (the way `scripts/test_real_agent.py` does)?
- Does the framework need to seed `UserSkillProfile` and inject `memory_manager` into `agent.context` (factory's `_attach_memory_context` is the only existing entry point)?
- The user's prompt mentioned `app/agent/tools/` and `cortexmem/tools/`; neither directory exists. Confirm whether to treat `app/tools/` as the canonical location going forward.
