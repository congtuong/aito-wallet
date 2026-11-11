import uuid

import pytest

from courtpay_agents.agent.llm.catalog import ProviderCatalogImpl
from courtpay_agents.agent.llm.credentials import FernetCredentialVault
from courtpay_agents.agent.llm.domain import MissingLLMKeyError
from courtpay_agents.agent.llm.service import LLMConfigService
from courtpay_agents.agent.llm.store import SqlAlchemyConfigStore
from courtpay_agents.agent.llm.validation import ConfigValidator
from courtpay_agents.crypto import decrypt_key, encrypt_key
from courtpay_agents.models.user_api_key import UserApiKey


class AllowAllGuard:
    def validate(self, url: str, *, field: str = "api_base") -> None:
        return None


def _service(db, changes=None):
    return LLMConfigService(
        catalog=ProviderCatalogImpl(),
        store=SqlAlchemyConfigStore(db),
        vault=FernetCredentialVault(encrypt_key, decrypt_key),
        validator=ConfigValidator(AllowAllGuard()),
        on_change=changes,
    )


@pytest.mark.asyncio
async def test_save_get_resolve_delete(db_session):
    user_id = uuid.uuid4()
    changed = []
    service = _service(db_session, changed.append)

    saved = await service.save(
        user_id,
        "openai",
        {"model": "gpt-4o", "api_key": "sk-secret"},
    )
    assert saved["configured"] is True
    assert saved["fields"]["api_key"] == "••••••••"

    fetched = await service.get(user_id)
    assert fetched["provider"] == "openai"
    assert "sk-secret" not in str(fetched)

    resolved = await service.resolve(user_id)
    assert resolved.provider == "openai"
    assert resolved.model == "gpt-4o"
    assert resolved.credentials == {"api_key": "sk-secret"}

    assert await service.delete(user_id) is True
    assert changed == [str(user_id), str(user_id)]
    with pytest.raises(MissingLLMKeyError):
        await service.resolve(user_id)


@pytest.mark.asyncio
async def test_resaving_non_secret_fields_keeps_the_saved_secret(db_session):
    user_id = uuid.uuid4()
    service = _service(db_session)
    await service.save(
        user_id,
        "openai",
        {"model": "gpt-4o", "api_key": "sk-secret"},
    )

    await service.save(user_id, "openai", {"model": "gpt-4o-mini"})
    resolved = await service.resolve(user_id)
    assert resolved.model == "gpt-4o-mini"
    assert resolved.credentials == {"api_key": "sk-secret"}


@pytest.mark.asyncio
async def test_legacy_single_key_row_still_resolves(db_session):
    user_id = uuid.uuid4()
    db_session.add(
        UserApiKey(
            user_id=user_id,
            provider="gemini",
            encrypted_key=encrypt_key("legacy-key"),
        )
    )
    await db_session.flush()

    resolved = await _service(db_session).resolve(user_id)
    assert resolved.provider == "gemini"
    assert resolved.model == "gemini-2.0-flash"
    assert resolved.credentials == {"api_key": "legacy-key"}
