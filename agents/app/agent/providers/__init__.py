"""LLM provider package and public registry API."""

# Import all providers to trigger registration.
from app.agent.providers.anthropic import AnthropicProvider
from app.agent.providers.gemini import GeminiProvider
from app.agent.providers.openai import OpenAIProvider
from app.agent.providers.openrouter import OpenRouterProvider
from app.agent.providers.zai import ZaiProvider
from app.agent.providers.registry import PROVIDERS, create_model, resolve_api_key

__all__ = ["PROVIDERS", "create_model", "resolve_api_key"]
