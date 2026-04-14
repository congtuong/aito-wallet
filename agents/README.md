# Agents Service

AI agent service with MCP tools integration for badminton expense management.

## Features

- **Multi-provider LLM support**: Gemini, OpenAI, Anthropic, OpenRouter
- **Bring Your Own Key (BYOK)**: Users can provide their own API keys
- **Session management**: Per-member chat sessions with history
- **Dual interface**: Web chat via CopilotKit + Telegram bot
- **MCP tools**: Access to expense management via MCP server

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
