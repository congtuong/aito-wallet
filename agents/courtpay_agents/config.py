"""Configuration settings for agents service."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# Root .env is the project source of truth (infra + all provider keys);
# resolve relative to this file so the service reads it from any CWD.
_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=str(_ROOT_ENV) if _ROOT_ENV.exists() else ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/badminton"

    # LLM Provider
    LLM_PROVIDER: str = "azure"  # azure | gemini | openai | anthropic | openrouter | zai
    LLM_MODEL: str = "azure/gpt-6-luna"

    # Chat is BYOK-only: provider keys live encrypted in ``user_api_keys``.
    # No GEMINI/OPENAI/ANTHROPIC/OPENROUTER/ZAI environment fallback exists.

    # Azure OpenAI (LiteLLM-backed). The key is used by offline harnesses and
    # probe scripts only; the user-facing chat path never reads it.
    AZURE_OPENAI_API_KEY: str | None = None
    AZURE_OPENAI_ENDPOINT: str | None = None
    # Embedding deployment for the memory layer (Azure OpenAI). The
    # memory used to need an OpenAI key and was therefore switched off.
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT: str = "text-embedding-3-small"
    # Cortexmem is opt-in and uses a dedicated embedding credential — never
    # the user's chat BYOK key and never the Azure chat key above.
    MEMORY_EMBEDDING_API_KEY: str | None = None
    MEMORY_EMBEDDING_MODEL: str = "text-embedding-3-small"
    MEMORY_EMBEDDING_ENDPOINT: str | None = None
    AZURE_OPENAI_DEPLOYMENT: str | None = None
    AZURE_OPENAI_API_VERSION: str = "2024-12-01-preview"

    # Cortexmem (A-Mem vector store + backend selection)
    QDRANT_URL: str = "http://qdrant:6333"
    PROFILE_BACKEND: str = "postgres"  # "postgres" (prod) | "file" (test/dev)

    # Comma-separated hosts allowed over http for self-hosted providers
    # (for example host.docker.internal for Ollama).
    LLM_ALLOWED_BASE_URL_HOSTS: str = "host.docker.internal"

    # Encryption for user API keys
    SYSTEM_ENCRYPTION_KEY: str | None = None

    # MCP Server (streamable-http transport uses /mcp endpoint)
    MCP_URL: str = "http://mcp:8002/mcp"
    # Required, no default. The API key authenticates every MCP tool call and
    # JWT_SECRET is what this service trusts for user identity; a
    # publicly-known literal would be an authentication bypass, so a missing
    # or placeholder value stops the process (same rule as the backend).
    MCP_API_KEY: str = Field(min_length=32)

    # Timeouts (seconds)
    AGENT_STREAM_CHUNK_TIMEOUT_SECONDS: int = 180
    MCP_TIMEOUT_SECONDS: int = 180

    # Telegram
    TELEGRAM_BOT_TOKEN: str | None = None
    TELEGRAM_MODE: str = "polling"  # "polling" or "webhook"
    TELEGRAM_WEBHOOK_URL: str | None = None
    TELEGRAM_WEBHOOK_SECRET: str | None = None

    # JWT Authentication
    JWT_SECRET: str = Field(min_length=32)

    # Application
    APP_TITLE: str = "Badminton Agent Service"
    APP_VERSION: str = "0.1.0"

    WEB_URL: str = "http://localhost"
    WEB_APP_BASE_URL: str = "http://localhost"  # Deep-link root for /events/{id}


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
