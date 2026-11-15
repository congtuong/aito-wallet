"""Chat-capable LiteLLM provider catalog and field contracts.

The catalog is generated from the installed LiteLLM metadata
(``proxy/public_endpoints/provider_create_fields.json``) and committed as
``catalog.generated.json``; regenerate with ``scripts/generate_llm_catalog.py``.
The hand-written part (allowlist, defaults, alternatives, field kinds) lives in
``catalog_build.py``, not here.

Adding a provider is a data change: add its id to ``CHAT_PROVIDER_IDS`` and
regenerate. The resolver, API, and frontend form never branch on provider ids.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from courtpay_agents.agent.llm.domain import (
    FieldRule,
    ProviderField,
    ProviderNotFoundError,
    ProviderSpec,
)

CATALOG_PATH = Path(__file__).with_name("catalog.generated.json")

# Providers we expose as verified chat providers. LiteLLM's raw provider list
# contains aliases, text-completion variants, and non-chat families; this is
# the support boundary, not a mirror of every entry in the package. The
# generated file contains only these ids.
CHAT_PROVIDER_IDS: tuple[str, ...] = (
    "openai",
    "azure",
    "gemini",
    "anthropic",
    "openrouter",
    "zai",
    "xai",
    "deepseek",
    "groq",
    "mistral",
    "cohere",
    "together_ai",
    "fireworks_ai",
    "bedrock",
    "vertex_ai",
    "ollama",
    "ollama_chat",
    "custom_openai",
    "perplexity",
    "deepinfra",
    "cerebras",
    "sambanova",
    "nebius",
    "nvidia_nim",
    "moonshot",
    "minimax",
    "dashscope",
    "volcengine",
    "huggingface",
    "replicate",
    "lambda_ai",
    "hyperbolic",
    "scaleway",
    "ovhcloud",
    "vllm",
    "lm_studio",
    "xinference",
    "oobabooga",
    "llamafile",
    "docker_model_runner",
    "litellm_proxy",
    "ai21",
    "databricks",
    "watsonx",
    "predibase",
    "friendliai",
    "meta_llama",
    "clarifai",
    "cloudflare",
    "viron",
    "novita",
)

# Aliases/internal names that must never appear in the picker.
HIDDEN_PROVIDER_IDS: frozenset[str] = frozenset(
    {
        "openai_like",
        "text-completion-openai",
        "text-completion-azure",
        "text-completion-anthropic",
        "azure_text",
        "anthropic_text",
        "cohere_chat",
        "custom_openai_like",
    }
)


def _provider_from_row(row: dict) -> ProviderSpec:
    return ProviderSpec(
        id=row["id"],
        label=row["label"],
        auth_mode=row.get("auth_mode", "api_key"),  # type: ignore[arg-type]
        fields=tuple(
            ProviderField(
                name=field["name"],
                label=field["label"],
                kind=field.get("kind", "text"),  # type: ignore[arg-type]
                required=bool(field.get("required")),
                secret=bool(field.get("secret")),
                placeholder=field.get("placeholder"),
                default=field.get("default"),
                options=tuple(field.get("options") or ()),
                help=field.get("help"),
            )
            for field in row["fields"]
        ),
        model_prefix=row.get("model_prefix"),
        default_model=row.get("default_model"),
        docs_url=row.get("docs_url"),
        experimental=bool(row.get("experimental")),
        rules=tuple(
            FieldRule(
                alternatives=tuple(
                    tuple(group) for group in rule.get("alternatives") or ()
                ),
                skip_model_prefixes=tuple(rule.get("skip_model_prefixes") or ()),
            )
            for rule in row.get("rules") or ()
        ),
    )


@lru_cache(maxsize=1)
def get_catalog() -> dict[str, ProviderSpec]:
    """Build the generated provider catalog once per process."""
    from litellm import provider_list

    installed = {str(getattr(item, "value", item)).lower() for item in provider_list}
    document = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    catalog: dict[str, ProviderSpec] = {}
    for row in document["providers"]:
        provider = str(row["id"]).lower()
        if (
            provider in HIDDEN_PROVIDER_IDS
            or provider not in CHAT_PROVIDER_IDS
            or provider not in installed
        ):
            continue
        catalog[provider] = _provider_from_row(row)
    return dict(sorted(catalog.items()))


def get_provider(provider: str) -> ProviderSpec:
    spec = get_catalog().get(provider.lower())
    if spec is None:
        raise ProviderNotFoundError(provider)
    return spec


class ProviderCatalogImpl:
    """Adapter exposing the cached catalog through the ProviderCatalog port."""

    def list_providers(self) -> list[ProviderSpec]:
        return list(get_catalog().values())

    def get(self, provider_id: str) -> ProviderSpec:
        return get_provider(provider_id)

    def models(self, provider_id: str, query: str = "", limit: int = 50) -> list[str]:
        from litellm import models_by_provider

        spec = self.get(provider_id)
        models = sorted(models_by_provider.get(spec.id, set()))
        if spec.default_model:
            models = [
                spec.default_model,
                *[item for item in models if item != spec.default_model],
            ]
        needle = query.strip().lower()
        if needle:
            models = [item for item in models if needle in item.lower()]
        return models[:limit]
