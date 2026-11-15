"""Build the runtime provider catalog from LiteLLM's own provider metadata.

LiteLLM ships ``proxy/public_endpoints/provider_create_fields.json``: the
credential fields the LiteLLM dashboard renders per provider. That is the
upstream source of truth for "which fields does provider X need". This module
turns it into the catalog the agents service serves at
``GET /api/llm/providers``.

Hand-written parts stay here, because LiteLLM metadata cannot express them:

- ``default_model``: LiteLLM's placeholders are generic (``gpt-3.5-turbo`` for
  DeepSeek and Groq) or proxy artefacts (``azure/my-deployment``). A wrong
  default is worse than none.
- ``required`` for BYOK: LiteLLM marks ``api_key`` optional when its own
  process can read an env var. A user's saved key has no env fallback here.
- ``requires_one_of``: Watsonx needs project_id *or* space_id; Bedrock and
  Azure accept several credential shapes. Per-field ``required`` cannot say
  "one of these".
- field kinds LiteLLM does not distinguish (``api_base`` is a URL,
  ``vertex_credentials`` is JSON pasted into a form).

Regenerate with ``python scripts/generate_llm_catalog.py`` (also run by the
drift test). Never edit ``catalog.generated.json`` by hand.
"""

from __future__ import annotations

import json
from importlib import metadata
from pathlib import Path
from typing import Any

from litellm import provider_list

# Imported lazily by the builder to keep this module importable without the
# runtime catalog: the allowlist lives next to the code that serves it.
from courtpay_agents.agent.llm.catalog import (
    CHAT_PROVIDER_IDS,
    HIDDEN_PROVIDER_IDS,
)

GENERATED_PATH = Path(__file__).with_name("catalog.generated.json")

# Providers the form was already verified against; they keep nicer labels and
# curated defaults. Everything else is exposed as experimental.
LABELS: dict[str, str] = {
    "openai": "OpenAI",
    "azure": "Azure OpenAI",
    "gemini": "Google Gemini",
    "anthropic": "Anthropic Claude",
    "openrouter": "OpenRouter",
    "zai": "Z.ai (Zhipu)",
    "custom_openai": "Custom OpenAI-compatible",
    "ollama": "Ollama (self-hosted)",
    "ollama_chat": "Ollama Chat (self-hosted)",
    "vllm": "vLLM (self-hosted)",
    "lm_studio": "LM Studio (self-hosted)",
    "xinference": "Xinference (self-hosted)",
    "oobabooga": "oobabooga (self-hosted)",
    "llamafile": "llamafile (self-hosted)",
    "docker_model_runner": "Docker Model Runner",
    "vertex_ai": "Google Vertex AI",
    "bedrock": "AWS Bedrock",
    "litellm_proxy": "LiteLLM Proxy",
}

DEFAULT_MODELS: dict[str, str] = {
    "openai": "gpt-4o",
    "azure": "azure/gpt-4o",
    "gemini": "gemini-3.8-flash",
    "anthropic": "claude-sonnet-4-5",
    "openrouter": "openai/gpt-4o-mini",
    "zai": "glm-5.1",
    "bedrock": "anthropic.claude-3-5-sonnet-20240620-v1:0",
    "vertex_ai": "gemini-3.8-flash",
    "ollama": "llama3.1",
    "ollama_chat": "llama3.1",
}

# BYOK has no env fallback, so fields LiteLLM labels optional are required here.
REQUIRED: dict[str, set[str]] = {
    # These read the account/host from api_base; without it the request fails.
    "cloudflare": {"api_base"},
    "databricks": {"api_base"},
    "custom_openai": {"api_base"},
    # BYOK only: without a pasted service-account JSON, google-auth falls back
    # to the server's application-default credentials.
    "vertex_ai": {"vertex_credentials"},
    "ollama": {"api_base"},
    "ollama_chat": {"api_base"},
    "vllm": {"api_base"},
    "lm_studio": {"api_base"},
    "xinference": {"api_base"},
    "oobabooga": {"api_base"},
    "llamafile": {"api_base"},
    "docker_model_runner": {"api_base"},
    "litellm_proxy": {"api_base"},
}

# Providers that work without a credential (self-hosted endpoints).
NO_AUTH = frozenset(
    {
        "ollama",
        "ollama_chat",
        "vllm",
        "lm_studio",
        "xinference",
        "oobabooga",
        "llamafile",
        "docker_model_runner",
    }
)

FIELD_DEFAULTS: dict[str, dict[str, str]] = {
    "azure": {"api_version": "2024-12-01-preview"},
    "bedrock": {"aws_region_name": "us-east-1"},
    "ollama": {"api_base": "http://host.docker.internal:11434"},
    "ollama_chat": {"api_base": "http://host.docker.internal:11434"},
    "vllm": {"api_base": "http://host.docker.internal:8000/v1"},
    "lm_studio": {"api_base": "http://host.docker.internal:1234/v1"},
    "xinference": {"api_base": "http://host.docker.internal:9997/v1"},
    "oobabooga": {"api_base": "http://host.docker.internal:5000/v1"},
    "llamafile": {"api_base": "http://host.docker.internal:8080/v1"},
    "docker_model_runner": {"api_base": "http://host.docker.internal:12434/engines/v1"},
}

# Fields the service accepts but the provider metadata omits.
EXTRA_FIELDS: dict[str, list[dict[str, Any]]] = {
    "azure": [
        {
            "name": "deployment",
            "label": "Deployment",
            "kind": "text",
            "required": False,
            "secret": False,
            "placeholder": "gpt-4o",
            "default": None,
            "options": [],
            "help": "Used when the model is a bare deployment name.",
        }
    ],
    # LiteLLM reads ``predibase_tenant_id`` from completion kwargs but its
    # provider metadata omits the field; Predibase refuses the request without
    # it (the runtime error message names ``tenant_id``, which LiteLLM
    # ignores).
    "predibase": [
        {
            "name": "predibase_tenant_id",
            "label": "Tenant ID",
            "kind": "text",
            "required": True,
            "secret": False,
            "placeholder": "Predibase tenant id",
            "default": None,
            "options": [],
            "help": "Required by Predibase for every request.",
        }
    ],
}

# Fields the dashboard exposes but BYOK must not: they point at credentials
# that live on the server (AWS profile files, web-identity endpoints, role
# assumption) instead of a key the user owns.
EXCLUDED_FIELDS: dict[str, frozenset[str]] = {
    "bedrock": frozenset(
        {
            "aws_profile_name",
            "aws_role_name",
            "aws_web_identity_token",
            "aws_session_name",
        }
    ),
}

# Credential rules: each rule needs one alternative group fully filled.
RULES: dict[str, list[dict[str, Any]]] = {
    "watsonx": [
        {"alternatives": [["api_key"], ["token"], ["zen_api_key"]]},
        {
            "alternatives": [["project_id"], ["space_id"]],
            "skip_model_prefixes": ["deployment/"],
        },
    ],
    "bedrock": [
        {
            "alternatives": [
                ["api_key"],
                ["aws_access_key_id", "aws_secret_access_key"],
            ]
        }
    ],
    "azure": [
        {
            "alternatives": [
                ["api_key"],
                ["azure_ad_token"],
                ["tenant_id", "client_id", "client_secret"],
            ]
        }
    ],
}

AUTH_MODES: dict[str, str] = {
    "azure": "azure",
    "bedrock": "aws",
    "vertex_ai": "gcp_service_account",
    "custom_openai": "custom_openai",
    "ollama": "no_auth",
    "ollama_chat": "no_auth",
    "vllm": "no_auth",
    "lm_studio": "no_auth",
    "xinference": "no_auth",
    "oobabooga": "no_auth",
    "llamafile": "no_auth",
    "docker_model_runner": "no_auth",
}

SPECIAL_IDS = frozenset(
    {
        "openai",
        "azure",
        "gemini",
        "anthropic",
        "openrouter",
        "zai",
        "bedrock",
        "vertex_ai",
        "ollama",
        "ollama_chat",
        "vllm",
        "lm_studio",
        "xinference",
        "oobabooga",
        "llamafile",
        "docker_model_runner",
        "custom_openai",
    }
)

# Maps LiteLLM's form field type to the kind the settings form renders.
FIELD_KINDS = {
    "password": "password",
    "select": "select",
    "textarea": "text",
    "upload": "json",
    "text": "text",
}

# LiteLLM reads ``base_model`` from completion kwargs (Azure deployment model
# detection, model/parameter resolution), so it stays a first-class field.

KIND_OVERRIDES = {"api_base": "url"}

# Secret by meaning, not only by widget type (a service-account JSON is pasted
# into a textarea, but it is a credential).
SECRET_KEYS = frozenset({"vertex_credentials", "service_account_json"})


def _litellm_fields_path() -> Path:
    import litellm

    return (
        Path(litellm.__file__).parent
        / "proxy"
        / "public_endpoints"
        / "provider_create_fields.json"
    )


def _installed_providers() -> set[str]:
    return {str(getattr(item, "value", item)).lower() for item in provider_list}


def _upstream_rows() -> dict[str, dict[str, Any]]:
    rows = json.loads(_litellm_fields_path().read_text())
    by_provider: dict[str, dict[str, Any]] = {}
    for row in rows:
        provider = str(row.get("litellm_provider") or "").lower()
        if not provider:
            continue
        # `openai` appears twice (OpenAI + "OpenAI-Compatible Endpoints");
        # keep the canonical provider row.
        if provider in by_provider and row["provider"].endswith("_Compatible"):
            continue
        by_provider[provider] = row
    return by_provider


def _field_kind(key: str, upstream_type: str) -> str:
    if key in KIND_OVERRIDES:
        return KIND_OVERRIDES[key]
    if key.endswith(("_endpoint", "_url")):
        return "url"
    return FIELD_KINDS.get(upstream_type, "text")


def _credential_fields(provider: str, row: dict[str, Any]) -> list[dict[str, Any]]:
    required = REQUIRED.get(provider, set())
    defaults = FIELD_DEFAULTS.get(provider, {})
    excluded = EXCLUDED_FIELDS.get(provider, frozenset())
    fields: list[dict[str, Any]] = []
    for raw in row.get("credential_fields") or []:
        key = str(raw.get("key") or "")
        if not key or key in excluded:
            continue
        upstream_type = str(raw.get("field_type") or "text")
        fields.append(
            {
                "name": key,
                "label": raw.get("label") or key,
                "kind": _field_kind(key, upstream_type),
                "required": bool(raw.get("required")) or key in required,
                "secret": upstream_type == "password" or key in SECRET_KEYS,
                "placeholder": raw.get("placeholder"),
                "default": defaults.get(key) or raw.get("default_value"),
                "options": [str(item) for item in raw.get("options") or []],
                "help": raw.get("tooltip"),
            }
        )
    return fields


def _base_fields(provider: str) -> list[dict[str, Any]]:
    """Fields for a provider LiteLLM has no metadata row for."""
    required = REQUIRED.get(provider, {"api_key"})
    defaults = FIELD_DEFAULTS.get(provider, {})
    return [
        {
            "name": "api_key",
            "label": "API key",
            "kind": "password",
            "required": "api_key" in required,
            "secret": True,
            "placeholder": "Provider API key",
            "default": defaults.get("api_key"),
            "options": [],
            "help": None,
        },
        {
            "name": "api_base",
            "label": "API base URL",
            "kind": "url",
            "required": "api_base" in required,
            "secret": False,
            "placeholder": "https://api.example.com/v1",
            "default": defaults.get("api_base"),
            "options": [],
            "help": "Only needed for a custom gateway or self-hosted endpoint.",
        },
    ]


def _model_field(provider: str) -> dict[str, Any]:
    default = DEFAULT_MODELS.get(provider) or None
    return {
        "name": "model",
        "label": "Model",
        "kind": "text",
        "required": True,
        "secret": False,
        "placeholder": default,
        "default": default,
        "options": [],
        "help": "LiteLLM model id. Pick a suggestion or enter one manually.",
    }


def build_catalog_document() -> dict[str, Any]:
    """Return the deterministic catalog document for the exposed providers."""
    upstream = _upstream_rows()
    installed = _installed_providers()
    providers: list[dict[str, Any]] = []

    for provider in sorted(CHAT_PROVIDER_IDS):
        if provider in HIDDEN_PROVIDER_IDS or provider not in installed:
            continue
        row = upstream.get(provider)
        row_fields = (
            _credential_fields(provider, row) if row else _base_fields(provider)
        )
        # BYOK has no env fallback: every provider that exposes an api_key and
        # has no credential alternatives needs one.
        if provider not in NO_AUTH and provider not in RULES:
            for field in row_fields:
                if field["name"] == "api_key":
                    field["required"] = True
        fields = [_model_field(provider), *row_fields, *EXTRA_FIELDS.get(provider, [])]
        providers.append(
            {
                "id": provider,
                "label": LABELS.get(provider)
                or (row or {}).get("provider_display_name")
                or provider.replace("_", " ").title(),
                "auth_mode": AUTH_MODES.get(provider, "api_key"),
                "model_prefix": None if provider == "custom_openai" else provider,
                "default_model": DEFAULT_MODELS.get(provider),
                "docs_url": f"https://docs.litellm.ai/docs/providers/{provider}",
                "experimental": provider not in SPECIAL_IDS,
                "rules": RULES.get(provider, []),
                "fields": fields,
            }
        )

    try:
        version = metadata.version("litellm")
    except metadata.PackageNotFoundError:  # pragma: no cover - editable installs
        version = "unknown"

    return {
        "generated_from": "litellm/proxy/public_endpoints/provider_create_fields.json",
        "litellm_version": version,
        "providers": providers,
    }


def catalog_document_json() -> str:
    return (
        json.dumps(
            build_catalog_document(), indent=2, ensure_ascii=False, sort_keys=False
        )
        + "\n"
    )
