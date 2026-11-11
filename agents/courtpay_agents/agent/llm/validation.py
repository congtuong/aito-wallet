"""Validation of user-submitted provider fields against a catalog spec."""

from __future__ import annotations

import json

from courtpay_agents.agent.llm.domain import (
    ConfigInput,
    LLMConfigError,
    ProviderField,
    ProviderSpec,
)
from courtpay_agents.agent.llm.ports import BaseUrlGuard


class ConfigValidator:
    """Split and validate a provider payload into secrets and connection config."""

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

        api_base = config.get("api_base")
        if api_base:
            self._url_guard.validate(api_base)

        return ConfigInput(
            provider=spec.id,
            model=model,
            credentials=credentials,
            config=config,
        )
