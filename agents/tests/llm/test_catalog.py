import pytest
from litellm import provider_list

from courtpay_agents.agent.llm.catalog import (
    CHAT_PROVIDER_IDS,
    HIDDEN_PROVIDER_IDS,
    ProviderCatalogImpl,
    get_catalog,
    get_provider,
)
from courtpay_agents.agent.llm.domain import ProviderNotFoundError


def test_catalog_is_chat_allowlist_only():
    catalog = get_catalog()
    assert len(catalog) >= 40
    assert set(catalog) <= set(CHAT_PROVIDER_IDS)
    assert not (set(catalog) & HIDDEN_PROVIDER_IDS)


def test_every_configured_provider_exists_in_litellm():
    installed = {str(getattr(item, "value", item)) for item in provider_list}
    # viron is not present in every LiteLLM build; the catalog filters it.
    missing = [p for p in CHAT_PROVIDER_IDS if p not in installed and p != "viron"]
    assert missing == []


@pytest.mark.parametrize(
    "provider",
    ["openai", "azure", "gemini", "anthropic", "openrouter", "zai", "xai", "deepseek", "groq", "bedrock", "vertex_ai", "ollama", "custom_openai"],
)
def test_representative_providers_are_configured(provider):
    spec = get_provider(provider)
    assert spec.fields
    assert any(f.name == "model" for f in spec.fields)


def test_secret_fields_are_marked():
    assert get_provider("openai").field("api_key").secret is True
    assert get_provider("bedrock").field("aws_secret_access_key").secret is True
    vertex_credentials = get_provider("vertex_ai").field("vertex_credentials")
    assert vertex_credentials.secret is True
    assert vertex_credentials.kind == "json"
    assert get_provider("ollama").field("api_key") is None


def test_unknown_provider_raises():
    with pytest.raises(ProviderNotFoundError):
        get_provider("not-a-provider")


def test_models_are_capped_and_searchable():
    catalog = ProviderCatalogImpl()
    models = catalog.models("openai", "gpt-4o", limit=10)
    assert models
    assert len(models) <= 10
    assert all("gpt-4o" in m.lower() for m in models)
