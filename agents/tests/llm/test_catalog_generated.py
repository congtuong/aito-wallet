"""The committed catalog must be generated from the installed LiteLLM.

A LiteLLM upgrade that adds, removes, or renames provider fields must fail
here instead of silently changing what the settings form collects.
"""

import json

from courtpay_agents.agent.llm.catalog import CATALOG_PATH, get_catalog, get_provider
from courtpay_agents.agent.llm.catalog_build import build_catalog_document

ALLOWED_KINDS = {"text", "password", "url", "json", "select"}


def test_committed_catalog_matches_installed_litellm():
    committed = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assert committed == build_catalog_document(), (
        "catalog.generated.json is stale; run scripts/generate_llm_catalog.py"
    )


def test_every_provider_starts_with_the_model_field():
    for spec in get_catalog().values():
        assert spec.fields[0].name == "model", spec.id
        assert spec.fields[0].required is True
        assert all(field.kind in ALLOWED_KINDS for field in spec.fields), spec.id


def test_azure_base_model_is_exposed():
    # LiteLLM reads kwargs['base_model'] for Azure deployment model detection.
    assert get_provider("azure").field("base_model") is not None


def test_watsonx_alternatives_are_modelled():
    spec = get_provider("watsonx")
    assert spec.field("project_id") is not None
    assert spec.field("space_id") is not None
    assert [rule.alternatives for rule in spec.rules] == [
        (("api_key",), ("token",), ("zen_api_key",)),
        (("project_id",), ("space_id",)),
    ]
    assert spec.rules[1].skip_model_prefixes == ("deployment/",)


def test_local_providers_require_a_base_url():
    assert get_provider("ollama").field("api_base").required is True
    assert get_provider("custom_openai").field("api_base").required is True


def test_api_key_is_required_without_alternatives():
    assert get_provider("deepseek").field("api_key").required is True
    assert get_provider("bedrock").field("api_key").required is False


def test_bedrock_and_azure_accept_alternative_credentials():
    assert get_provider("bedrock").rules
    assert get_provider("azure").rules
    assert get_provider("azure").field("api_version").default == "2024-12-01-preview"


def test_credentials_cannot_come_from_server_side_state():
    # Bedrock: ambient AWS profile/role/web-identity are not offered.
    bedrock = get_provider("bedrock")
    for name in (
        "aws_profile_name",
        "aws_role_name",
        "aws_web_identity_token",
        "aws_session_name",
    ):
        assert bedrock.field(name) is None
    # Vertex: without a pasted credential document google-auth uses ADC.
    assert get_provider("vertex_ai").field("vertex_credentials").required is True
