"""Configuration for the MCP server."""
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    MCP_PORT: int = 8002
    # Required, no default. This service authenticates every tool call with
    # MCP_API_KEY; booting with a publicly-known literal would be an
    # authentication bypass, so a missing or placeholder value must stop the
    # process (backend does the same).
    MCP_API_KEY: str = Field(min_length=32)
    BACKEND_URL: str = "http://localhost:8000"
    # Shared secret for service-to-service calls to the backend. Required:
    # every tool call now goes over HTTP and the backend rejects a caller
    # without it, so booting without it would only fail at the first tool.
    SERVICE_API_KEY: str = Field(min_length=16)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
