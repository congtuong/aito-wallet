"""Agent package - LLM provider registry and agent factory.

The public symbols live in the modules that define them. They are
resolved on first use so that importing anything from this package does
not pull the whole provider tree onto the importer's dependency path.
"""

from __future__ import annotations

__all__ = [
    "PROVIDERS",
    "LLMKeyRequiredError",
    "UserLLMConfig",
    "create_model",
    "resolve_api_key",
    "resolve_user_llm",
]

_LAZY = {
    "PROVIDERS": "courtpay_agents.agent.providers.registry",
    "create_model": "courtpay_agents.agent.providers.registry",
    "resolve_api_key": "courtpay_agents.agent.providers.registry",
    "resolve_user_llm": "courtpay_agents.agent.providers.registry",
    "LLMKeyRequiredError": "courtpay_agents.agent.providers.registry",
    "UserLLMConfig": "courtpay_agents.agent.providers.registry",
}


def __getattr__(name: str):
    """Resolve a public symbol on first use (PEP 562)."""
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    return getattr(importlib.import_module(module), name)
