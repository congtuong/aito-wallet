"""LLM provider registry system following Open-Closed Principle."""

import os
import uuid
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    import agno.models.base


@runtime_checkable
class ModelProvider(Protocol):
    """Protocol for LLM model providers.

    This allows adding new providers without modifying factory code.
    """

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> "agno.models.base.Model":
        """Create a model instance.

        Args:
            model_id: Optional model ID override
            api_key: Optional API key override (falls back to system key)

        Returns:
            A model instance
        """
        ...


# Registry of all available providers
PROVIDERS: dict[str, type[ModelProvider]] = {}


def register_provider(name: str):
    """Decorator to register a provider class.

    This follows the Open-Closed Principle:
    - Open for extension: Add new providers by decorating with @register_provider
    - Closed for modification: No factory code changes needed

    Args:
        name: Provider name (e.g., "gemini", "openai")

    Returns:
        Decorator function
    """

    def decorator(cls):
        PROVIDERS[name] = cls
        return cls

    return decorator


def create_model(provider: str, model_id: str | None = None, api_key: str | None = None) -> "agno.models.base.Model":
    """Create a model instance from a provider.

    Args:
        provider: Provider name (must be registered)
        model_id: Optional model ID override
        api_key: Optional API key override

    Returns:
        A model instance

    Raises:
        ValueError: If provider is not registered
    """
    if provider not in PROVIDERS:
        available = list(PROVIDERS.keys())
        raise ValueError(f"Unknown provider: {provider}. Available: {available}")

    return PROVIDERS[provider]().create_model(model_id, api_key)


async def resolve_api_key(db: AsyncSession, user_id: uuid.UUID, provider: str) -> str | None:
    """Resolve API key for a user and provider.

    Resolution chain:
    1. User's encrypted key from database (decrypted)
    2. System environment variable
    3. None (no key available)

    Args:
        db: Database session
        user_id: User ID
        provider: Provider name

    Returns:
        API key string or None if not available
    """
    from courtpay_agents.models.user_api_key import UserApiKey
    from courtpay_agents.crypto import decrypt_key
    from courtpay_agents.config import settings

    # 1. Check user's encrypted key
    stmt = select(UserApiKey).where(
        UserApiKey.user_id == user_id,
        UserApiKey.provider == provider,
    )
    result = await db.execute(stmt)
    user_key = result.scalar_one_or_none()

    if user_key:
        return decrypt_key(user_key.encrypted_key)

    # 2. Fallback to system environment variable
    env_var_name = f"{provider.upper()}_API_KEY"
    system_key = getattr(settings, env_var_name, None) or os.getenv(env_var_name)

    return system_key
