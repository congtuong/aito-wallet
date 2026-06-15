"""Configuration settings for agents service."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/badminton"

    # LLM Provider
    LLM_PROVIDER: str = "gemini"  # gemini | openai | anthropic | openrouter | zai
    LLM_MODEL: str = "gemini-2.0-flash"

    # System API Keys (fallback when user has no own key)
    GEMINI_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    OPENROUTER_API_KEY: str | None = None
    ZAI_API_KEY: str | None = None

    # Encryption for user API keys
    SYSTEM_ENCRYPTION_KEY: str | None = None

    # Qdrant Vector Store
    QDRANT_URL: str = "http://qdrant:6333"

    # User Skill Profile (Hermes USER.md analog) — per authenticated user
    # "file" for tests/single-replica, "postgres" for multi-replica prod
    PROFILE_BACKEND: str = "postgres"
    PROFILE_BASE_PATH: str = "data/profiles"  # used only when PROFILE_BACKEND=file

    # LLM-rendered profile block (A-Mem hot path)
    # When True, calls llm_render_profile() to summarize notes; falls back to
    # deterministic profile.to_compact_prompt() if LLM unavailable or fails.
    LLM_RENDER_PROFILE: bool = True
    LLM_RENDER_BUDGET_TOKENS: int = 600

    # Lesson-aware retry on tool failure (interceptor.py)
    # When True, after a tool fails, look up a matching learned_lesson for the
    # error_class, re-prompt LLM with the lesson to get corrected args, re-execute.
    # Falls back to blind retry (re-execute with same args) if no lesson.
    # Max 1 retry per turn (session_state["retry_used"] gate).
    ENABLE_LESSON_RETRY: bool = True

    # MCP Server (streamable-http transport uses /mcp endpoint)
    MCP_URL: str = "http://mcp:8002/mcp"
    MCP_API_KEY: str = "dev-mcp-key-change-in-production"

    # Timeouts (seconds)
    AGENT_STREAM_CHUNK_TIMEOUT_SECONDS: int = 180
    MCP_TIMEOUT_SECONDS: int = 180

    # Telegram
    TELEGRAM_BOT_TOKEN: str | None = None
    TELEGRAM_MODE: str = "polling"  # "polling" or "webhook"
    TELEGRAM_WEBHOOK_URL: str | None = None
    TELEGRAM_WEBHOOK_SECRET: str | None = None

    # JWT Authentication
    JWT_SECRET: str = "dev-secret-change-in-production"

    # Application
    APP_TITLE: str = "Badminton Agent Service"
    APP_VERSION: str = "0.1.0"

    WEB_URL: str = "http://localhost"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
