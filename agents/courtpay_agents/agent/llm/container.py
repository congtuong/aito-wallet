"""Composition root for the LLM configuration application layer."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.llm.catalog import ProviderCatalogImpl
from courtpay_agents.agent.llm.credentials import FernetCredentialVault
from courtpay_agents.agent.llm.security import NetworkBaseUrlGuard
from courtpay_agents.agent.llm.service import LLMConfigService
from courtpay_agents.agent.llm.store import SqlAlchemyConfigStore
from courtpay_agents.agent.llm.validation import ConfigValidator
from courtpay_agents.config import settings
from courtpay_agents.crypto import decrypt_key, encrypt_key


def _allowed_hosts() -> list[str]:
    raw = settings.LLM_ALLOWED_BASE_URL_HOSTS or ""
    return [item.strip().lower() for item in raw.split(",") if item.strip()]


def build_llm_config_service(
    db: AsyncSession,
    *,
    on_change=None,
) -> LLMConfigService:
    return LLMConfigService(
        catalog=ProviderCatalogImpl(),
        store=SqlAlchemyConfigStore(db),
        vault=FernetCredentialVault(encrypt_key, decrypt_key),
        validator=ConfigValidator(NetworkBaseUrlGuard(allowed_hosts=_allowed_hosts())),
        on_change=on_change,
    )
