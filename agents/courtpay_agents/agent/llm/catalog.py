"""Chat-capable LiteLLM provider catalog and field contracts.

The catalog is the single place that knows which LiteLLM providers are
user-configurable and which fields each provider needs. Adding a provider is a
data change here; the resolver, API, and frontend form do not branch on
provider ids.
"""

from __future__ import annotations

import re
from functools import lru_cache

from courtpay_agents.agent.llm.domain import (
    ProviderField,
    ProviderNotFoundError,
    ProviderSpec,
)

# Providers we expose as verified chat providers. LiteLLM's raw provider list
# contains aliases, text-completion variants, and non-chat families; this is
# the support boundary, not a mirror of every entry in the package.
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
    "xinference",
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


def _model_field(default: str | None = None) -> ProviderField:
    return ProviderField(
        name="model",
        label="Model",
        required=True,
        placeholder=default,
        default=default,
        help="LiteLLM model id. Pick a suggestion or enter one manually.",
    )


def _api_key(required: bool = True) -> ProviderField:
    return ProviderField(
        name="api_key",
        label="API key",
        kind="password",
        required=required,
        secret=True,
        placeholder="Provider API key",
    )


def _api_base(required: bool = False, default: str | None = None) -> ProviderField:
    return ProviderField(
        name="api_base",
        label="API base URL",
        kind="url",
        required=required,
        default=default,
        placeholder="https://api.example.com/v1",
        help="Only needed for a custom gateway or self-hosted endpoint.",
    )


def _spec(
    provider: str,
    label: str,
    *,
    auth_mode: str,
    fields: tuple[ProviderField, ...],
    model_prefix: str | None = None,
    default_model: str | None = None,
    docs_url: str | None = None,
    experimental: bool = False,
) -> ProviderSpec:
    return ProviderSpec(
        id=provider,
        label=label,
        auth_mode=auth_mode,  # type: ignore[arg-type]
        fields=fields,
        model_prefix=model_prefix,
        default_model=default_model,
        docs_url=docs_url,
        experimental=experimental,
    )


def _special_specs() -> dict[str, ProviderSpec]:
    docs = "https://docs.litellm.ai/docs/providers"
    specs = {
        "openai": _spec(
            "openai",
            "OpenAI",
            auth_mode="api_key",
            fields=(_model_field("gpt-4o"), _api_key(), _api_base()),
            model_prefix="openai",
            default_model="gpt-4o",
            docs_url=docs,
        ),
        "azure": _spec(
            "azure",
            "Azure OpenAI",
            auth_mode="azure",
            fields=(
                _model_field("azure/gpt-4o"),
                _api_key(),
                _api_base(required=True),
                ProviderField(
                    name="deployment",
                    label="Deployment",
                    required=False,
                    placeholder="gpt-4o",
                    help="Used when the model is a bare deployment name.",
                ),
                ProviderField(
                    name="api_version",
                    label="API version",
                    required=False,
                    default="2024-12-01-preview",
                ),
            ),
            model_prefix="azure",
            default_model="azure/gpt-4o",
            docs_url=docs,
        ),
        "gemini": _spec(
            "gemini",
            "Google Gemini",
            auth_mode="api_key",
            fields=(_model_field("gemini-2.0-flash"), _api_key(), _api_base()),
            model_prefix="gemini",
            default_model="gemini-2.0-flash",
            docs_url=docs,
        ),
        "anthropic": _spec(
            "anthropic",
            "Anthropic Claude",
            auth_mode="api_key",
            fields=(_model_field("claude-sonnet-4-5"), _api_key(), _api_base()),
            model_prefix="anthropic",
            default_model="claude-sonnet-4-5",
            docs_url=docs,
        ),
        "openrouter": _spec(
            "openrouter",
            "OpenRouter",
            auth_mode="api_key",
            fields=(_model_field("openai/gpt-4o-mini"), _api_key(), _api_base()),
            model_prefix="openrouter",
            default_model="openai/gpt-4o-mini",
            docs_url=docs,
        ),
        "zai": _spec(
            "zai",
            "Z.ai (Zhipu)",
            auth_mode="api_key",
            fields=(_model_field("glm-5.1"), _api_key(), _api_base()),
            model_prefix="zai",
            default_model="glm-5.1",
            docs_url=docs,
        ),
        "bedrock": _spec(
            "bedrock",
            "AWS Bedrock",
            auth_mode="aws",
            fields=(
                _model_field("anthropic.claude-3-5-sonnet-20240620-v1:0"),
                ProviderField(
                    name="aws_access_key_id",
                    label="AWS access key ID",
                    required=True,
                    secret=True,
                ),
                ProviderField(
                    name="aws_secret_access_key",
                    label="AWS secret access key",
                    kind="password",
                    required=True,
                    secret=True,
                ),
                ProviderField(
                    name="aws_region_name",
                    label="AWS region",
                    required=True,
                    default="us-east-1",
                ),
            ),
            model_prefix="bedrock",
            default_model="anthropic.claude-3-5-sonnet-20240620-v1:0",
            docs_url=docs,
        ),
        "vertex_ai": _spec(
            "vertex_ai",
            "Google Vertex AI",
            auth_mode="gcp_service_account",
            fields=(
                _model_field("gemini-2.0-flash"),
                ProviderField(
                    name="service_account_json",
                    label="Service account JSON",
                    kind="json",
                    required=True,
                    secret=True,
                ),
                ProviderField(
                    name="project",
                    label="GCP project",
                    required=True,
                ),
                ProviderField(
                    name="location",
                    label="Location",
                    required=False,
                    default="us-central1",
                ),
            ),
            model_prefix="vertex_ai",
            default_model="gemini-2.0-flash",
            docs_url=docs,
        ),
        "ollama": _spec(
            "ollama",
            "Ollama (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field("llama3.1"),
                _api_base(required=True, default="http://host.docker.internal:11434"),
            ),
            model_prefix="ollama",
            default_model="llama3.1",
            docs_url=docs,
        ),
        "ollama_chat": _spec(
            "ollama_chat",
            "Ollama Chat (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field("llama3.1"),
                _api_base(required=True, default="http://host.docker.internal:11434"),
            ),
            model_prefix="ollama_chat",
            default_model="llama3.1",
            docs_url=docs,
        ),
        "vllm": _spec(
            "vllm",
            "vLLM (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:8000/v1"),
            ),
            model_prefix="vllm",
        ),
        "lm_studio": _spec(
            "lm_studio",
            "LM Studio (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:1234/v1"),
            ),
            model_prefix="lm_studio",
        ),
        "xinference": _spec(
            "xinference",
            "Xinference (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:9997/v1"),
            ),
            model_prefix="xinference",
        ),
        "oobabooga": _spec(
            "oobabooga",
            "oobabooga (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:5000/v1"),
            ),
            model_prefix="oobabooga",
        ),
        "llamafile": _spec(
            "llamafile",
            "llamafile (self-hosted)",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:8080/v1"),
            ),
            model_prefix="llamafile",
        ),
        "docker_model_runner": _spec(
            "docker_model_runner",
            "Docker Model Runner",
            auth_mode="no_auth",
            fields=(
                _model_field(),
                _api_base(required=True, default="http://host.docker.internal:12434/engines/v1"),
            ),
            model_prefix=None,
        ),
        "custom_openai": _spec(
            "custom_openai",
            "Custom OpenAI-compatible",
            auth_mode="custom_openai",
            fields=(
                _model_field(),
                _api_key(),
                _api_base(required=True),
            ),
            model_prefix=None,
            docs_url=docs,
        ),
    }
    return specs


def _generic_spec(provider: str) -> ProviderSpec:
    label = re.sub(r"[_-]+", " ", provider).title()
    return _spec(
        provider,
        label,
        auth_mode="api_key",
        fields=(_model_field(), _api_key(), _api_base()),
        model_prefix=provider,
        experimental=True,
        docs_url="https://docs.litellm.ai/docs/providers",
    )


@lru_cache(maxsize=1)
def get_catalog() -> dict[str, ProviderSpec]:
    """Build the verified chat-provider catalog once per process."""
    from litellm import provider_list

    installed = {
        str(getattr(item, "value", item)).lower() for item in provider_list
    }
    specials = _special_specs()
    catalog: dict[str, ProviderSpec] = {}
    for provider in CHAT_PROVIDER_IDS:
        if provider in HIDDEN_PROVIDER_IDS or provider not in installed:
            continue
        catalog[provider] = specials.get(provider, _generic_spec(provider))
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
