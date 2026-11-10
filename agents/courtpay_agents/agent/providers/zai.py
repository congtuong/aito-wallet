"""Z.ai (Zhipu AI International) provider."""

from agno.models.openai.like import OpenAILike

from courtpay_agents.agent.providers.registry import register_provider


@register_provider("zai")
class ZaiProvider:
    """Z.ai LLM provider (OpenAI-compatible API)."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAILike:
        """Create a Z.ai model instance.

        Args:
            model_id: Model ID (defaults to "glm-4"). Supports "glm-5.1", "glm-5", etc.
            api_key: API key supplied by the user

        Returns:
            Z.ai model instance
        """
        key = api_key
        # International Zhipu AI (z.ai) base URL
        base_url = "https://api.z.ai/api/paas/v4"

        return OpenAILike(
            id=model_id or "glm-5.1",
            api_key=key,
            base_url=base_url,
        )
