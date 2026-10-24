"""Anthropic provider."""

import os

from agno.models.anthropic import Claude

from courtpay_agents.agent.providers.registry import register_provider
from courtpay_agents.config import settings


@register_provider("anthropic")
class AnthropicProvider:
    """Anthropic Claude LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> Claude:
        """Create a Claude model instance.

        Args:
            model_id: Model ID (defaults to "claude-sonnet-4-5")
            api_key: API key (defaults to ANTHROPIC_API_KEY env var)

        Returns:
            Claude model instance
        """
        key = api_key or settings.ANTHROPIC_API_KEY or os.getenv("ANTHROPIC_API_KEY")
        return Claude(id=model_id or "claude-sonnet-4-5", api_key=key)
