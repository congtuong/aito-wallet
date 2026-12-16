# Agents Service

AI agent service with MCP tools integration for badminton expense management.

## Features

- **Multi-provider LLM support**: Gemini, OpenAI, Anthropic, OpenRouter
- **Bring Your Own Key (BYOK)**: Chat is BYOK-only — each user stores their own provider key; the service has no deployment-wide chat key fallback
- **Session management**: Per-member chat sessions with history
- **Dual interface**: Web chat via CopilotKit + Telegram bot
- **MCP tools**: Access to expense management via MCP server
- **Code-level routing**: the user message is classified in Python, so
  the model sees only the tools of the matched module
- **Optional per-user memory** (cortexmem + Postgres profile store); it is
  off unless a dedicated embedding credential is configured

## How a turn works

1. `courtpay_agents/agent/routing.py` classifies the message against a keyword
   table (diacritic-insensitive). The winning module decides which
   tools are exposed and which operating rules are injected.
2. `courtpay_agents/agent/factory.py` builds the agent with only those tools
   (`MCPTools(include_tools=...)`, intersected with the tool catalogue
   the MCP server really offers) and a lean system prompt.
3. The model calls a tool, then answers.
4. The reflection runs in the background: the turn is summarised into
   the user's profile and into the vector store.

The module skills live in `courtpay_agents/agent/skills/module-*/SKILL.md`:
`allowed-tools` in the frontmatter is the module's tool list, the body
is its operating rules. The router reads both — do not duplicate them
in code.

## The harness

`harness/` is the eval framework; `scenarios/` and `evals/` are the
corpus. An eval is a JSON file: the journey, what the assistant has to
do, and which dimension it covers (the 12 decomposition dimensions of
the scenario-explorer skill).

```bash
# what is in the corpus
uv run python scripts/run_harness.py list
uv run python scripts/run_harness.py coverage

# run it against the live stack
uv run python scripts/run_harness.py run --filter settle
uv run python scripts/run_harness.py run --trials 2 --save current

# what changed against the accepted run
uv run python scripts/run_harness.py compare current

# do the skill rules still match the tools?
uv run python scripts/run_harness.py check-rules
```

Grading is deterministic by default: the tool calls, the arguments, the
answer and the latency. An eval can ask for a model grader (a rubric)
or for a human review instead.

`scripts/simulate_user_cases.py` is the older runner over the same
corpus; `scripts/measure_chat_latency.py` reports the latency of a real
turn.

### Architecture A/B: single agent vs team

The harness drives the AG-UI endpoint, which is the single agent, so it
cannot compare architectures. `courtpay_agents/arch_eval/` does that at
the factory level: 100 read-only turns built from the tenant's real
members, expenses, events and recurring rows, each with its expected
tool, required arguments, cross-module groups and facts the answer must
contain. Both arms run through the same read-only allowlist; arm A is
the production path (`prepare_chat_run` + `arun`), arm B the route-mode
team. The result file is a checkpoint: a killed run resumes where it
stopped.

```bash
EVAL_TENANT_ID=... EVAL_USER_ID=... \
uv run python -m courtpay_agents.arch_eval.runner --limit 10
```

Grading is deterministic (`arch_eval/grader.py`): provider failures are
reported and excluded, never scored as a wrong pick.

## Installation

```bash
uv sync
```

## Environment Variables

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/dbname

# Default model when the user's BYOK provider matches
LLM_PROVIDER=gemini  # gemini | openai | anthropic | openrouter
LLM_MODEL=gemini-3.8-flash

# There are no global chat LLM keys. Users add their own in Settings → AI.
# Optional dedicated credential for cortexmem embeddings:
# MEMORY_EMBEDDING_API_KEY=
# MEMORY_EMBEDDING_MODEL=text-embedding-3-small

# Encryption for user API keys
SYSTEM_ENCRYPTION_KEY=your-fernet-key

# MCP Server
MCP_URL=http://mcp:8002/mcp

# Telegram
TELEGRAM_BOT_TOKEN=your-bot-token
```

## Running

```bash
uv run uvicorn courtpay_agents.main:app --reload
```

## API Endpoints

Every `/api` response uses the same REST envelope as the backend:
`{"ok": true, "data": …}` on success, `{"ok": false, "error": {"code", "message"}}`
on failure (422 adds `error.fields`). `/health` and the `/agui` event stream are
**not** wrapped — the AG-UI protocol owns its own stream.

- `POST /api/chat/message` - Send message to agent
- `GET /api/chat/sessions` - List chat sessions
- `GET /api/llm/providers` - Chat-capable provider catalog + dynamic field contracts
- `GET /api/llm/providers/{id}/models` - Model suggestions for one provider
- `GET /api/llm/config` - Active per-user LLM configuration (masked)
- `PUT /api/llm/config` - Validate, encrypt and save the active configuration
- `DELETE /api/llm/config` - Remove the active configuration (204)
- `POST /api/keys` / `GET /api/keys` / `DELETE /api/keys/{provider}` - Legacy BYOK compatibility
- `GET /api/v1/preferences` / `PATCH /api/v1/preferences` - Read/update scalar preferences
- `GET /api/telegram/link-token` - Deep-link token to connect a Telegram account
- `GET /api/telegram/status` - Whether the tenant has a linked Telegram chat
- `POST /api/telegram/webhook` - Telegram update webhook

## Telegram Commands

- `/start` - Link account or welcome
- `/help` - Show help message
- Text messages - Forwarded to AI agent
