"""Google Gemini provider."""

from agno.models.google import Gemini

from courtpay_agents.agent.providers.registry import register_provider


@register_provider("gemini")
class GeminiProvider:
    """Google Gemini LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> Gemini:
        """Create a Gemini model instance.

        Args:
            model_id: Model ID (defaults to "gemini-2.0-flash")
            api_key: API key supplied by the user

        Returns:
            Gemini model instance
        """
        key = api_key
        return Gemini(id=model_id or "gemini-2.0-flash", api_key=key)
