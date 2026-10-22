# Agents Service

AI agent service with MCP tools integration for badminton expense management.

## Features

- **Multi-provider LLM support**: Gemini, OpenAI, Anthropic, OpenRouter
- **Bring Your Own Key (BYOK)**: Users can provide their own API keys
- **Session management**: Per-member chat sessions with history
- **Dual interface**: Web chat via CopilotKit + Telegram bot
- **MCP tools**: Access to expense management via MCP server
- **Code-level routing**: the user message is classified in Python, so
  the model sees only the tools of the matched module
- **Per-user memory** (cortexmem + Postgres profile store) on Azure
  embeddings through LiteLLM

## How a turn works

1. `app/agent/routing.py` classifies the message against a keyword
   table (diacritic-insensitive). The winning module decides which
   tools are exposed and which operating rules are injected.
2. `app/agent/factory.py` builds the agent with only those tools
   (`MCPTools(include_tools=...)`, intersected with the tool catalogue
   the MCP server really offers) and a lean system prompt.
3. The model calls a tool, then answers.
4. The reflection runs in the background: the turn is summarised into
   the user's profile and into the vector store.

The module skills live in `app/agent/skills/module-*/SKILL.md`:
`allowed-tools` in the frontmatter is the module's tool list, the body
is its operating rules. The router reads both — do not duplicate them
in code.

## Scenario suite

`scenarios/` holds 30 scenarios (70 turns) that run against the live
stack through the real AG-UI endpoint:

```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/simulate_user_cases.py
```

`scripts/measure_chat_latency.py` reports the latency of a real turn.

## Installation

```bash
uv sync
```

## Environment Variables

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/dbname

# LLM Provider
LLM_PROVIDER=gemini  # gemini | openai | anthropic | openrouter
LLM_MODEL=gemini-2.0-flash

# System API Keys (fallback)
GEMINI_API_KEY=your-key
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key
OPENROUTER_API_KEY=your-key

# Encryption for user API keys
SYSTEM_ENCRYPTION_KEY=your-fernet-key

# MCP Server
MCP_URL=http://mcp:8002/sse

# Telegram
TELEGRAM_BOT_TOKEN=your-bot-token
```

## Running

```bash
uv run uvicorn app.main:app --reload
```

## API Endpoints

- `POST /api/chat/message` - Send message to agent
- `GET /api/chat/sessions` - List chat sessions
- `POST /api/keys` - Store encrypted API key
- `GET /api/keys` - List user's API keys (masked)
- `DELETE /api/keys/{provider}` - Remove API key

## Telegram Commands

- `/start` - Link account or welcome
- `/help` - Show help message
- Text messages - Forwarded to AI agent
