"""Narrow ports used by the LLM configuration application layer."""

from __future__ import annotations

import uuid
from typing import Protocol

from courtpay_agents.agent.llm.domain import (
    ConfigInput,
    ProviderSpec,
    StoredLLMConfig,
    UserLLMConfig,
)


class ProviderCatalog(Protocol):
    def list_providers(self) -> list[ProviderSpec]: ...

    def get(self, provider_id: str) -> ProviderSpec: ...

    def models(self, provider_id: str, query: str = "", limit: int = 50) -> list[str]: ...


class CredentialVault(Protocol):
    def encrypt(self, credentials: dict[str, str]) -> str: ...

    def decrypt(self, blob: str) -> dict[str, str]: ...


class ConfigStore(Protocol):
    async def get_active(self, user_id: uuid.UUID) -> StoredLLMConfig | None: ...

    async def save(
        self,
        user_id: uuid.UUID,
        config: ConfigInput,
        encrypted_credentials: str,
    ) -> StoredLLMConfig: ...

    async def delete(self, user_id: uuid.UUID) -> bool: ...


class ModelFactory(Protocol):
    def build(self, config: UserLLMConfig): ...


class BaseUrlGuard(Protocol):
    def validate(self, url: str, *, field: str = "api_base") -> None: ...
