"""LLM provider registry system following Open-Closed Principle."""

import uuid
from dataclasses import dataclass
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
        ValueError: If the provider is unknown or no explicit API key is supplied.
    """
    if provider not in PROVIDERS:
        available = list(PROVIDERS.keys())
        raise ValueError(f"Unknown provider: {provider}. Available: {available}")

    # There is deliberately no environment fallback: the user-facing assistant
    # is BYOK-only, so a missing personal key must fail instead of silently
    # spending the deployment's global key.
    if not api_key:
        raise LLMKeyRequiredError()

    return PROVIDERS[provider]().create_model(model_id, api_key)


class LLMKeyRequiredError(ValueError):
    """The caller has no personal LLM key on file."""

    def __init__(self) -> None:
        super().__init__(
            "No LLM API key on file. Add your own provider key in Settings → AI."
        )


@dataclass(frozen=True)
class UserLLMConfig:
    """The provider/model/key resolved from a user's BYOK record."""

    provider: str
    model_id: str | None
    api_key: str


async def resolve_user_llm(db: AsyncSession, user_id: uuid.UUID) -> UserLLMConfig:
    """Resolve the active BYOK key and the provider/model it belongs to.

    The user's most recently saved key is authoritative. There is no
    environment fallback — a deployment-wide key must never be spent on
    behalf of a user who has not configured their own.
    """
    from courtpay_agents.config import settings
    from courtpay_agents.crypto import decrypt_key
    from courtpay_agents.models.user_api_key import UserApiKey

    stmt = (
        select(UserApiKey)
        .where(UserApiKey.user_id == user_id)
        .order_by(UserApiKey.created_at.desc(), UserApiKey.id.desc())
        .limit(1)
    )
    user_key = (await db.execute(stmt)).scalar_one_or_none()
    if user_key is None:
        raise LLMKeyRequiredError()

    if user_key.provider not in PROVIDERS:
        raise ValueError(
            f"Unknown stored provider: {user_key.provider}. "
            "Save a supported key in Settings → AI."
        )

    # Use the configured model only when the user's provider matches the
    # deployment default; otherwise let the provider pick its own default.
    model_id = (
        settings.LLM_MODEL
        if user_key.provider == settings.LLM_PROVIDER
        else None
    )
    return UserLLMConfig(
        provider=user_key.provider,
        model_id=model_id,
        api_key=decrypt_key(user_key.encrypted_key),
    )


async def resolve_api_key(
    db: AsyncSession, user_id: uuid.UUID, provider: str
) -> str | None:
    """Return the user's key for one provider, or None.

    Kept for callers that need a specific provider. No environment fallback.
    """
    from courtpay_agents.crypto import decrypt_key
    from courtpay_agents.models.user_api_key import UserApiKey

    stmt = select(UserApiKey).where(
        UserApiKey.user_id == user_id,
        UserApiKey.provider == provider,
    )
    user_key = (await db.execute(stmt)).scalar_one_or_none()
    if user_key is None:
        return None
    return decrypt_key(user_key.encrypted_key)
