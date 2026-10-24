"""OpenAI provider."""

import os

from agno.models.openai.chat import OpenAIChat

from courtpay_agents.agent.providers.registry import register_provider
from courtpay_agents.config import settings


@register_provider("openai")
class OpenAIProvider:
    """OpenAI LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAIChat:
        """Create an OpenAI model instance.

        Args:
            model_id: Model ID (defaults to "gpt-4o")
            api_key: API key (defaults to OPENAI_API_KEY env var)

        Returns:
            OpenAI model instance
        """
        key = api_key or settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY")
        return OpenAIChat(id=model_id or "gpt-4o", api_key=key)
