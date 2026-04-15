"""Google Gemini provider."""

import os

from agno.models.google import Gemini

from app.agent.providers.registry import register_provider
from app.config import settings


@register_provider("gemini")
class GeminiProvider:
    """Google Gemini LLM provider."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> Gemini:
        """Create a Gemini model instance.

        Args:
            model_id: Model ID (defaults to "gemini-2.0-flash")
            api_key: API key (defaults to GEMINI_API_KEY env var)

        Returns:
            Gemini model instance
        """
        key = api_key or settings.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY")
        return Gemini(id=model_id or "gemini-2.0-flash", api_key=key)
