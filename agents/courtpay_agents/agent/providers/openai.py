"""OpenAI provider."""

from agno.models.openai.chat import OpenAIChat

from courtpay_agents.agent.providers.registry import register_provider


@register_provider("openai")
class OpenAIProvider:
    """OpenAI LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> OpenAIChat:
        """Create an OpenAI model instance.

        Args:
            model_id: Model ID (defaults to "gpt-4o")
            api_key: API key supplied by the user

        Returns:
            OpenAI model instance
        """
        key = api_key
        return OpenAIChat(id=model_id or "gpt-4o", api_key=key)
