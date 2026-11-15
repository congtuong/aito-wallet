"""Validation of user-submitted provider fields against a catalog spec."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit

from courtpay_agents.agent.llm.domain import (
    ConfigInput,
    LLMConfigError,
    ProviderSpec,
)
from courtpay_agents.agent.llm.ports import BaseUrlGuard


def _url_values(value: Any) -> Iterator[str]:
    """Every http(s) URL embedded in a credential document.

    Requests (used by google-auth) lowercases the scheme and strips surrounding
    whitespace before sending, so the scan must be case-insensitive and
    whitespace-tolerant too.
    """
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.lower().startswith(("http://", "https://")):
            yield candidate
    elif isinstance(value, dict):
        for item in value.values():
            yield from _url_values(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _url_values(item)


class ConfigValidator:
    """Split and validate a provider payload into secrets and connection config."""

    # Fields holding a credential document rather than a plain secret.
    CREDENTIAL_JSON_FIELDS = frozenset({"vertex_credentials", "service_account_json"})
    # Google credential types whose outbound endpoints we can guard.
    ALLOWED_CREDENTIAL_TYPES = frozenset({"service_account", "authorized_user"})

    def __init__(self, url_guard: BaseUrlGuard) -> None:
        self._url_guard = url_guard

    def validate(self, spec: ProviderSpec, fields: dict[str, str]) -> ConfigInput:
        allowed = {field.name: field for field in spec.fields}
        unknown = sorted(set(fields) - set(allowed))
        if unknown:
            raise LLMConfigError(
                f"Unknown field(s) for {spec.label}: {', '.join(unknown)}",
                code="unknown_llm_field",
                fields={name: "Unknown field." for name in unknown},
            )

        values: dict[str, str] = {}
        errors: dict[str, str] = {}
        for field in spec.fields:
            raw = fields.get(field.name)
            value = raw.strip() if isinstance(raw, str) else raw
            if not value:
                if field.default:
                    value = field.default
                elif field.required:
                    errors[field.name] = "This field is required."
            if value and field.kind == "json":
                try:
                    json.loads(value)
                except (TypeError, ValueError):
                    errors[field.name] = "Enter valid JSON."
            if value and field.kind == "select" and field.options:
                if value not in field.options:
                    errors[field.name] = "Choose a valid option."
            if value:
                values[field.name] = str(value)

        if errors:
            raise LLMConfigError(
                "Some provider fields are invalid.",
                code="invalid_llm_fields",
                fields=errors,
            )

        model = values.pop("model", None) or spec.default_model
        if not model:
            raise LLMConfigError(
                "A model is required.",
                code="missing_llm_model",
                fields={"model": "Enter a model id."},
            )

        self.check_values(spec, values)
        self.check_rules(spec, values, model)

        credentials: dict[str, str] = {}
        config: dict[str, str] = {}
        for field in spec.fields:
            value = values.get(field.name)
            if value is None:
                continue
            if field.secret:
                credentials[field.name] = value
            elif field.name != "model":
                config[field.name] = value

        return ConfigInput(
            provider=spec.id,
            model=model,
            credentials=credentials,
            config=config,
        )

    def check_stored(
        self, spec: ProviderSpec, values: dict[str, str], model: str
    ) -> None:
        """Re-check a stored configuration before it reaches the provider SDK.

        The catalog changes between releases; a row saved under an older
        contract must not silently fall back to ambient credentials (ADC files,
        ~/.aws/credentials) just because a newly-required field is absent.

        Runs on every chat turn, so it stays offline: credential documents are
        checked structurally, not by resolving their URLs. Save-time validation
        resolves every host.
        """
        missing = {
            field.name: "This field is required."
            for field in spec.fields
            if field.required and not values.get(field.name)
        }
        if missing:
            raise LLMConfigError(
                "The saved provider configuration is incomplete. Save it again.",
                code="invalid_llm_fields",
                fields=missing,
            )
        for field in spec.fields:
            value = values.get(field.name)
            if (
                value
                and field.kind == "json"
                and field.name in self.CREDENTIAL_JSON_FIELDS
            ):
                self._check_credential_json(field.name, value, guard_urls=False)
        self.check_rules(spec, values, model)

    def check_values(self, spec: ProviderSpec, values: dict[str, str]) -> None:
        """Guard every URL the provider SDK will call, under its own name.

        ``api_base`` is the obvious one, but ``aws_bedrock_runtime_endpoint``
        becomes boto3's ``endpoint_url`` and a service-account document carries
        a ``token_uri`` that google-auth refreshes.
        """
        for field in spec.fields:
            value = values.get(field.name)
            if not value:
                continue
            if field.kind == "url":
                self._url_guard.validate(value, field=field.name)
            elif field.kind == "json" and field.name in self.CREDENTIAL_JSON_FIELDS:
                self._check_credential_json(field.name, value)

    def _check_credential_json(
        self, field_name: str, value: str, *, guard_urls: bool = True
    ) -> None:
        try:
            document = json.loads(value)
        except (TypeError, ValueError) as exc:
            raise self._field_error(field_name, "Enter valid JSON.") from exc
        if not isinstance(document, dict):
            raise self._field_error(field_name, "Enter a JSON object.")

        credential_type = document.get("type")
        if credential_type not in self.ALLOWED_CREDENTIAL_TYPES:
            raise self._field_error(field_name, "Unsupported credential type.")

        # token_uri drives google-auth's refresh POST. Read it by name instead
        # of relying on the URL scan, so a mixed-case or whitespace-padded
        # value cannot slip through next to some public URL.
        token_uri = document.get("token_uri")
        if not isinstance(token_uri, str) or not token_uri.strip():
            raise self._field_error(
                field_name, "Credential JSON must include token_uri."
            )
        normalised = token_uri.strip()
        parsed = urlsplit(normalised)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise self._field_error(field_name, "token_uri must be an http(s) URL.")

        if guard_urls:
            self._url_guard.validate(normalised, field=field_name)
            for url in _url_values(document):
                if url != normalised:
                    self._url_guard.validate(url, field=field_name)

    @staticmethod
    def _field_error(field_name: str, message: str) -> LLMConfigError:
        return LLMConfigError(
            "Some provider fields are invalid.",
            code="invalid_llm_fields",
            fields={field_name: message},
        )

    @staticmethod
    def check_rules(spec: ProviderSpec, values: dict[str, str], model: str) -> None:
        """Enforce "one of these credential shapes" for providers that need it.

        Watsonx accepts ``api_key``/``token``/``zen_api_key``, and separately
        ``project_id`` *or* ``space_id`` (neither for ``deployment/`` models);
        Bedrock and Azure accept several credential shapes. No single field is
        required, so this cannot live on ``ProviderField.required``.
        """
        for rule in spec.rules:
            if any(model.startswith(prefix) for prefix in rule.skip_model_prefixes):
                continue
            if any(
                all(values.get(name) for name in group) for group in rule.alternatives
            ):
                continue

            alternatives = " or ".join(" + ".join(group) for group in rule.alternatives)
            message = f"Provide one of: {alternatives}."
            raise LLMConfigError(
                "Some provider fields are invalid.",
                code="invalid_llm_fields",
                fields={name: message for group in rule.alternatives for name in group},
            )
