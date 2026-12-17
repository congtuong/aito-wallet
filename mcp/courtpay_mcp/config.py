"""Configuration for the MCP server."""
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    DATABASE_URL: str = "postgresql+asyncpg://app:password@localhost:5432/badminton"
    MCP_PORT: int = 8002
    # Required, no default. This service authenticates every tool call with
    # MCP_API_KEY and trusts JWTs signed with JWT_SECRET; booting with a
    # publicly-known literal would be an authentication bypass, so a missing
    # or placeholder value must stop the process (backend does the same).
    MCP_API_KEY: str = Field(min_length=32)
    JWT_SECRET: str = Field(min_length=32)
    BACKEND_URL: str = "http://localhost:8000"
    ACTION_TOKEN_SECRET: str | None = None
    TELEGRAM_BOT_TOKEN: str | None = None
    EMAIL_ENABLED: bool = False
    SMTP_HOST: str | None = None

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
