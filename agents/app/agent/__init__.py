"""Agent package - LLM provider registry and agent factory."""

# Import all providers to trigger registration
from app.agent.provider_gemini import GeminiProvider
from app.agent.provider_openai import OpenAIProvider
from app.agent.provider_anthropic import AnthropicProvider
from app.agent.provider_openrouter import OpenRouterProvider

from app.agent.providers import PROVIDERS, create_model, resolve_api_key

__all__ = ["PROVIDERS", "create_model", "resolve_api_key"]
