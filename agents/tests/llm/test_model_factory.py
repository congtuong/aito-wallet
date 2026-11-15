from courtpay_agents.agent.llm.domain import UserLLMConfig
from courtpay_agents.agent.llm.model_factory import LiteLLMModelFactory, normalise_model_id


def _config(provider, model, credentials=None, config=None):
    return UserLLMConfig(
        provider=provider,
        model=model,
        credentials=credentials or {"api_key": "key"},
        config=config or {},
    )


def test_normalises_provider_prefixed_ids():
    assert normalise_model_id(_config("openai", "gpt-4o")) == "openai/gpt-4o"
    assert normalise_model_id(_config("openai", "openai/gpt-4o")) == "openai/gpt-4o"


def test_azure_model_uses_deployment_prefix():
    assert normalise_model_id(_config("azure", "gpt-4o")) == "azure/gpt-4o"
    assert normalise_model_id(_config("azure", "azure/gpt-4o")) == "azure/gpt-4o"


def test_openrouter_keeps_its_provider_prefix():
    assert (
        normalise_model_id(_config("openrouter", "openai/gpt-4o-mini"))
        == "openrouter/openai/gpt-4o-mini"
    )


def test_custom_openai_routes_through_the_openai_adapter():
    # LiteLLM has no custom_openai provider; a bare id fails with
    # "LLM Provider NOT provided".
    assert normalise_model_id(_config("custom_openai", "my-model")) == "openai/my-model"
    assert (
        normalise_model_id(_config("custom_openai", "openai/my-model"))
        == "openai/my-model"
    )


def test_factory_passes_connection_fields():
    model = LiteLLMModelFactory().build(
        _config(
            "custom_openai",
            "my-model",
            config={"api_base": "https://gateway.example.com/v1"},
        )
    )
    assert model.id == "openai/my-model"
    assert model.api_base == "https://gateway.example.com/v1"


def test_factory_drops_params_the_selected_model_rejects():
    # Reasoning models reject Agno's default temperature/top_p; LiteLLM must
    # be allowed to drop them instead of failing the turn.
    model = LiteLLMModelFactory().build(_config("openai", "o3-mini"))
    assert model.request_params["drop_params"] is True


def test_bedrock_credentials_are_request_params():
    model = LiteLLMModelFactory().build(
        _config(
            "bedrock",
            "anthropic.claude-3-5-sonnet",
            credentials={
                "aws_access_key_id": "AK",
                "aws_secret_access_key": "SK",
                "aws_region_name": "us-east-1",
            },
            config={},
        )
    )
    assert model.request_params["aws_region_name"] == "us-east-1"


def test_provider_fields_are_forwarded_by_name():
    model = LiteLLMModelFactory().build(
        _config(
            "watsonx",
            "granite-3-8b-instruct",
            credentials={"api_key": "k", "project_id": "p"},
            config={"region_name": "us-south"},
        )
    )
    assert model.request_params["project_id"] == "p"
    assert model.request_params["region_name"] == "us-south"
    assert model.api_key == "k"
    # Fields with a dedicated slot are not duplicated into request kwargs.
    assert "api_key" not in model.request_params
    assert "api_base" not in model.request_params


def test_legacy_vertex_field_names_map_to_litellm_names():
    model = LiteLLMModelFactory().build(
        _config(
            "vertex_ai",
            "gemini-2.0-flash",
            credentials={"service_account_json": "{}"},
            config={"project": "p", "location": "us-central1"},
        )
    )
    assert model.request_params["vertex_credentials"] == "{}"
    assert model.request_params["vertex_project"] == "p"
    assert model.request_params["vertex_location"] == "us-central1"


def test_base_model_is_forwarded_to_litellm():
    # LiteLLM uses base_model for Azure deployment model detection.
    model = LiteLLMModelFactory().build(
        _config(
            "azure",
            "azure/my-deployment",
            credentials={"api_key": "k"},
            config={
                "api_base": "https://x.openai.azure.com",
                "base_model": "gpt-4o",
            },
        )
    )
    assert model.request_params["base_model"] == "gpt-4o"
