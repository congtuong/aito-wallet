"""Configuration for the MCP server."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    DATABASE_URL: str = "postgresql+asyncpg://app:password@localhost:5432/badminton"
    MCP_PORT: int = 8002
    MCP_API_KEY: str = "dev-mcp-key-change-in-production"
    JWT_SECRET: str = "dev-secret-change-in-production"
    BACKEND_URL: str = "http://localhost:8000"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def is_production(self) -> bool:
        """Check if running with default dev secrets (not safe for production)."""
        return (
            self.MCP_API_KEY != "dev-mcp-key-change-in-production"
            and self.JWT_SECRET != "dev-secret-change-in-production"
        )


settings = Settings()
