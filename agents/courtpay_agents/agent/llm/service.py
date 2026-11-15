"""Application service for reading and writing BYOK configurations."""

from __future__ import annotations

import uuid

from courtpay_agents.agent.llm.domain import (
    LLMConfigError,
    MissingLLMKeyError,
    ProviderSpec,
    UserLLMConfig,
)
from courtpay_agents.agent.llm.ports import (
    ConfigStore,
    CredentialVault,
    ProviderCatalog,
)
from courtpay_agents.agent.llm.validation import ConfigValidator

# Field names used by rows saved before the catalog was generated from
# LiteLLM's metadata. Kept so an existing Vertex configuration still resolves
# and still renders in Settings instead of looking unset.
_LEGACY_FIELD_ALIASES = {
    "service_account_json": "vertex_credentials",
    "project": "vertex_project",
    "location": "vertex_location",
}


class LLMConfigService:
    def __init__(
        self,
        *,
        catalog: ProviderCatalog,
        store: ConfigStore,
        vault: CredentialVault,
        validator: ConfigValidator,
        on_change=None,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._vault = vault
        self._validator = validator
        self._on_change = on_change

    def providers(self) -> list[ProviderSpec]:
        return self._catalog.list_providers()

    def models(self, provider: str, query: str = "", limit: int = 50) -> list[str]:
        return self._catalog.models(provider, query, limit)

    async def get(self, user_id: uuid.UUID) -> dict:
        stored = await self._store.get_active(user_id)
        if stored is None:
            return {"configured": False, "provider": None, "model": None, "fields": {}}
        spec = self._catalog.get(stored.provider)
        credentials = self._decrypt(stored)
        return self._public_view(spec, stored, credentials)

    async def save(
        self, user_id: uuid.UUID, provider: str, fields: dict[str, str]
    ) -> dict:
        spec = self._catalog.get(provider)
        # A masked secret in the form means "keep the saved value". Merge it
        # before validation so re-saving a non-secret field does not force the
        # user to paste the key again.
        existing = await self._store.get_active(user_id)
        if existing is not None and existing.provider == spec.id:
            try:
                saved = self._decrypt(existing)
            except LLMConfigError:
                saved = {}
            for field in spec.secret_fields:
                if not (fields.get(field.name) or "").strip() and saved.get(field.name):
                    fields[field.name] = saved[field.name]
        config = self._validator.validate(spec, fields)
        encrypted = self._vault.encrypt(config.credentials)
        stored = await self._store.save(user_id, config, encrypted)
        if self._on_change:
            self._on_change(str(user_id))
        return self._public_view(spec, stored, config.credentials)

    async def delete(self, user_id: uuid.UUID) -> bool:
        deleted = await self._store.delete(user_id)
        if deleted and self._on_change:
            self._on_change(str(user_id))
        return deleted

    async def resolve(self, user_id: uuid.UUID) -> UserLLMConfig:
        stored = await self._store.get_active(user_id)
        if stored is None:
            raise MissingLLMKeyError()
        spec = self._catalog.get(stored.provider)
        credentials = self._decrypt(stored)
        model = stored.model or spec.default_model
        if not model:
            raise LLMConfigError(
                "The saved provider has no model. Save the configuration again.",
                code="missing_llm_model",
                fields={"model": "Choose a model."},
            )
        config = self._normalise_keys(stored.config)
        self._validator.check_stored(
            spec, {"model": model, **config, **credentials}, model
        )
        return UserLLMConfig(
            provider=spec.id,
            model=model,
            credentials=credentials,
            config=config,
        )

    def _decrypt(self, stored) -> dict[str, str]:
        if stored.encrypted_credentials:
            return self._normalise_keys(
                self._vault.decrypt(stored.encrypted_credentials)
            )
        if stored.legacy_encrypted_key:
            return self._normalise_keys(
                self._vault.decrypt_legacy(stored.legacy_encrypted_key)
            )
        raise LLMConfigError(
            "The saved provider has no credentials. Save the configuration again.",
            code="invalid_llm_credentials",
        )

    @staticmethod
    def _normalise_keys(values: dict[str, str]) -> dict[str, str]:
        return {
            _LEGACY_FIELD_ALIASES.get(key, key): value for key, value in values.items()
        }

    @staticmethod
    def _public_view(spec: ProviderSpec, stored, credentials: dict[str, str]) -> dict:
        stored_config = LLMConfigService._normalise_keys(stored.config)
        fields: dict[str, str] = {}
        for field in spec.fields:
            if field.name == "model":
                fields[field.name] = stored.model or spec.default_model or ""
            elif field.secret:
                fields[field.name] = "••••••••" if credentials.get(field.name) else ""
            else:
                fields[field.name] = stored_config.get(field.name, field.default or "")
        return {
            "configured": True,
            "provider": spec.id,
            "provider_label": spec.label,
            "model": stored.model or spec.default_model,
            "fields": fields,
        }
