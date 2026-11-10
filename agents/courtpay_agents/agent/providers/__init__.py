"""LLM provider package and public registry API."""

# Import all providers to trigger registration (decorator side effects).
from courtpay_agents.agent.providers.anthropic import AnthropicProvider  # noqa: F401
from courtpay_agents.agent.providers.azure import AzureOpenAIProvider  # noqa: F401
from courtpay_agents.agent.providers.gemini import GeminiProvider  # noqa: F401
from courtpay_agents.agent.providers.openai import OpenAIProvider  # noqa: F401
from courtpay_agents.agent.providers.openrouter import OpenRouterProvider  # noqa: F401
from courtpay_agents.agent.providers.zai import ZaiProvider  # noqa: F401
from courtpay_agents.agent.providers.registry import (
    PROVIDERS,
    LLMKeyRequiredError,
    UserLLMConfig,
    create_model,
    resolve_api_key,
    resolve_user_llm,
)

__all__ = [
    "PROVIDERS",
    "LLMKeyRequiredError",
    "UserLLMConfig",
    "create_model",
    "resolve_api_key",
    "resolve_user_llm",
]
