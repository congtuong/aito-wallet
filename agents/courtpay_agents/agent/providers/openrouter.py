"""OpenRouter provider."""

from agno.models.openai.like import OpenAILike

from courtpay_agents.agent.providers.registry import register_provider


@register_provider("openrouter")
class OpenRouterProvider:
    """OpenRouter LLM provider (OpenAI-compatible API)."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAILike:
        """Create an OpenRouter model instance.

        Args:
            model_id: Model ID (defaults to "openai/gpt-oss-20b")
            api_key: API key supplied by the user

        Returns:
            OpenRouter model instance
        """
        key = api_key
        return OpenAILike(
            id=model_id or "openai/gpt-oss-20b",
            api_key=key,
            base_url="https://openrouter.ai/api/v1",
        )
