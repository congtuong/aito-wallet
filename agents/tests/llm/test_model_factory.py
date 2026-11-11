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


def test_custom_openai_keeps_model_as_written():
    assert normalise_model_id(_config("custom_openai", "my-model")) == "my-model"


def test_factory_passes_connection_fields():
    model = LiteLLMModelFactory().build(
        _config(
            "custom_openai",
            "my-model",
            config={"api_base": "https://gateway.example.com/v1"},
        )
    )
    assert model.id == "my-model"
    assert model.api_base == "https://gateway.example.com/v1"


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
