"""Anthropic provider."""

from agno.models.anthropic import Claude

from courtpay_agents.agent.providers.registry import register_provider


@register_provider("anthropic")
class AnthropicProvider:
    """Anthropic Claude LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> Claude:
        """Create a Claude model instance.

        Args:
            model_id: Model ID (defaults to "claude-sonnet-4-5")
            api_key: API key supplied by the user

        Returns:
            Claude model instance
        """
        key = api_key
        return Claude(id=model_id or "claude-sonnet-4-5", api_key=key)
