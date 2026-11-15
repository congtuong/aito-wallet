"""Domain types for per-user LLM provider configuration.

This module is deliberately free of FastAPI, SQLAlchemy, LiteLLM, and
encryption imports. Everything here can be unit-tested without infrastructure.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Literal

FieldKind = Literal["text", "password", "url", "json", "select"]
AuthMode = Literal[
    "api_key",
    "azure",
    "aws",
    "gcp_service_account",
    "no_auth",
    "custom_openai",
]


class LLMConfigError(ValueError):
    """A user-facing configuration error with optional field mapping."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "invalid_llm_config",
        fields: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.fields = fields or {}


class ProviderNotFoundError(LLMConfigError):
    def __init__(self, provider: str) -> None:
        super().__init__(
            f"Unknown LLM provider: {provider}",
            code="unknown_llm_provider",
            fields={"provider": "Choose a provider from the catalog."},
        )


class MissingLLMKeyError(LLMConfigError):
    def __init__(self) -> None:
        super().__init__(
            "No LLM configuration on file. Add your own provider key in Settings → AI.",
            code="llm_key_required",
        )


@dataclass(frozen=True)
class ProviderField:
    """One field the provider-specific settings form must collect."""

    name: str
    label: str
    kind: FieldKind = "text"
    required: bool = False
    secret: bool = False
    placeholder: str | None = None
    default: str | None = None
    options: tuple[str, ...] = ()
    help: str | None = None

    def public_dict(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "kind": self.kind,
            "required": self.required,
            "secret": self.secret,
            "placeholder": self.placeholder,
            "default": self.default,
            "options": list(self.options),
            "help": self.help,
        }


@dataclass(frozen=True)
class FieldRule:
    """A credential rule: one of ``alternatives`` must be fully filled.

    Watsonx accepts an API key *or* a token, and separately a project id *or*
    a space id; Azure and Bedrock accept several credential shapes. Per-field
    ``required`` cannot express alternatives, so these are explicit rules.
    """

    alternatives: tuple[tuple[str, ...], ...]
    skip_model_prefixes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProviderSpec:
    """Everything the backend and frontend need to configure one provider."""

    id: str
    label: str
    auth_mode: AuthMode
    fields: tuple[ProviderField, ...]
    model_prefix: str | None = None
    default_model: str | None = None
    docs_url: str | None = None
    experimental: bool = False
    rules: tuple[FieldRule, ...] = ()

    def field(self, name: str) -> ProviderField | None:
        return next((item for item in self.fields if item.name == name), None)

    @property
    def secret_fields(self) -> tuple[ProviderField, ...]:
        return tuple(item for item in self.fields if item.secret)

    @property
    def config_fields(self) -> tuple[ProviderField, ...]:
        return tuple(item for item in self.fields if not item.secret)

    def public_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "auth_mode": self.auth_mode,
            "model_prefix": self.model_prefix,
            "default_model": self.default_model,
            "docs_url": self.docs_url,
            "experimental": self.experimental,
            "fields": [item.public_dict() for item in self.fields],
        }


@dataclass(frozen=True)
class ConfigInput:
    """Validated, split configuration ready for persistence."""

    provider: str
    model: str
    credentials: dict[str, str] = field(default_factory=dict)
    config: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class UserLLMConfig:
    """A persisted configuration, with secrets decrypted for one request."""

    provider: str
    model: str
    credentials: dict[str, str]
    config: dict[str, str]

    @property
    def fingerprint(self) -> str:
        """Stable cache key fragment for provider/model/config/credential ids."""
        # Never hash the secret value into logs; this is only an in-memory key
        # so a changed credential produces a different cache entry.
        payload = {
            "provider": self.provider,
            "model": self.model,
            "config": self.config,
            "credentials": sorted(self.credentials),
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:16]


@dataclass(frozen=True)
class StoredLLMConfig:
    """Persistence shape before secrets are decrypted."""

    provider: str
    model: str
    encrypted_credentials: str | None
    legacy_encrypted_key: str | None
    config: dict[str, str]
    created_at: object | None = None
