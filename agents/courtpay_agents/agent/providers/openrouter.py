"""OpenRouter provider."""

import os

from agno.models.openai.like import OpenAILike

from courtpay_agents.agent.providers.registry import register_provider
from courtpay_agents.config import settings


@register_provider("openrouter")
class OpenRouterProvider:
    """OpenRouter LLM provider (OpenAI-compatible API)."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAILike:
        """Create an OpenRouter model instance.

        Args:
            model_id: Model ID (defaults to "openai/gpt-oss-20b")
            api_key: API key (defaults to OPENROUTER_API_KEY env var)

        Returns:
            OpenRouter model instance
        """
        key = api_key or settings.OPENROUTER_API_KEY or os.getenv("OPENROUTER_API_KEY")
        return OpenAILike(
            id=model_id or "openai/gpt-oss-20b",
            api_key=key,
            base_url="https://openrouter.ai/api/v1",
        )
