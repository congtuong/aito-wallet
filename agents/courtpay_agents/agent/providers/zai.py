"""Z.ai (Zhipu AI International) provider."""

import os

from agno.models.openai.like import OpenAILike

from courtpay_agents.agent.providers.registry import register_provider
from courtpay_agents.config import settings


@register_provider("zai")
class ZaiProvider:
    """Z.ai LLM provider (OpenAI-compatible API)."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAILike:
        """Create a Z.ai model instance.

        Args:
            model_id: Model ID (defaults to "glm-4"). Supports "glm-5.1", "glm-5", etc.
            api_key: API key (defaults to ZAI_API_KEY env var)

        Returns:
            Z.ai model instance
        """
        key = api_key or settings.ZAI_API_KEY or os.getenv("ZAI_API_KEY")
        # International Zhipu AI (z.ai) base URL
        base_url = "https://api.z.ai/api/paas/v4"

        return OpenAILike(
            id=model_id or "glm-5.1",
            api_key=key,
            base_url=base_url,
        )
