import json

import pytest

from courtpay_agents.agent.llm.catalog import get_provider
from courtpay_agents.agent.llm.domain import LLMConfigError
from courtpay_agents.agent.llm.security import NetworkBaseUrlGuard
from courtpay_agents.agent.llm.validation import ConfigValidator


class AllowAllGuard:
    def validate(self, url: str, *, field: str = "api_base") -> None:
        return None


def test_splits_secrets_from_connection_config():
    result = ConfigValidator(AllowAllGuard()).validate(
        get_provider("openai"),
        {"model": "gpt-4o", "api_key": "sk-1", "api_base": "https://x.test/v1"},
    )
    assert result.credentials == {"api_key": "sk-1"}
    assert result.config == {"api_base": "https://x.test/v1"}
    assert result.model == "gpt-4o"


def test_required_fields_are_field_level_errors():
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("openai"), {"model": "gpt-4o"}
        )
    assert exc.value.fields == {"api_key": "This field is required."}


def test_unknown_fields_are_rejected():
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("openai"), {"model": "gpt-4o", "api_key": "x", "bogus": "1"}
        )
    assert "bogus" in exc.value.fields


def test_default_model_is_used_when_missing():
    result = ConfigValidator(AllowAllGuard()).validate(
        get_provider("openai"), {"api_key": "sk-1"}
    )
    assert result.model == "gpt-4o"


def test_invalid_json_secret_is_rejected():
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-2.0-flash",
                "vertex_credentials": "not-json",
                "vertex_project": "p",
                "vertex_location": "us-central1",
            },
        )
    assert "vertex_credentials" in exc.value.fields


def test_watsonx_needs_a_project_or_a_space():
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("watsonx"), {"model": "granite-3", "api_key": "x"}
        )
    assert "project_id" in exc.value.fields
    assert "space_id" in exc.value.fields


def test_watsonx_accepts_a_space_alone():
    result = ConfigValidator(AllowAllGuard()).validate(
        get_provider("watsonx"),
        {"model": "granite-3", "api_key": "x", "space_id": "space-1"},
    )
    assert result.config["space_id"] == "space-1"


def test_watsonx_deployment_models_need_neither_id():
    result = ConfigValidator(AllowAllGuard()).validate(
        get_provider("watsonx"), {"model": "deployment/abc", "api_key": "x"}
    )
    assert result.model == "deployment/abc"


def test_azure_accepts_a_service_principal_trio():
    result = ConfigValidator(AllowAllGuard()).validate(
        get_provider("azure"),
        {
            "model": "azure/gpt-4o",
            "api_base": "https://x.openai.azure.com",
            "tenant_id": "t",
            "client_id": "c",
            "client_secret": "s",
        },
    )
    assert result.credentials == {"client_secret": "s"}
    assert result.config["tenant_id"] == "t"
    assert result.config["client_id"] == "c"


def test_api_base_goes_through_the_guard():
    class RejectGuard:
        def validate(self, url, *, field="api_base"):
            raise LLMConfigError("blocked", fields={field: "blocked"})

    with pytest.raises(LLMConfigError):
        ConfigValidator(RejectGuard()).validate(
            get_provider("openai"),
            {"model": "gpt-4o", "api_key": "x", "api_base": "http://169.254.169.254"},
        )


def test_every_url_field_goes_through_the_guard():
    """A provider-specific endpoint is forwarded too (bedrock → boto3)."""
    seen = []

    class RecordingGuard:
        def validate(self, url, *, field="api_base"):
            seen.append((field, url))

    ConfigValidator(RecordingGuard()).validate(
        get_provider("bedrock"),
        {
            "model": "anthropic.claude-3-5-sonnet",
            "api_key": "k",
            "aws_bedrock_runtime_endpoint": "https://bedrock-runtime.example.com",
        },
    )
    assert seen == [
        ("aws_bedrock_runtime_endpoint", "https://bedrock-runtime.example.com")
    ]


def _service_account(
    token_uri: str = "https://oauth2.googleapis.com/token",
    auth_uri: str = "https://accounts.google.com/o/oauth2/auth",
    credential_type: str = "service_account",
) -> dict:
    return {
        "type": credential_type,
        "project_id": "p",
        "private_key_id": "kid",
        "private_key": "fake-key-material",
        "client_email": "svc@p.iam.gserviceaccount.com",
        "client_id": "123",
        "token_uri": token_uri,
        "auth_uri": auth_uri,
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/svc",
    }


def _service_account_json(
    token_uri: str = "https://oauth2.googleapis.com/token", **kwargs
) -> str:
    return json.dumps(_service_account(token_uri=token_uri, **kwargs))


def test_vertex_requires_user_owned_credentials(monkeypatch):
    """ADC on the server must not satisfy a BYOK config."""
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/adc.json")
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
            },
        )
    assert "vertex_credentials" in exc.value.fields


def test_bedrock_does_not_accept_ambient_aws_credentials(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIAAMBIENT")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "ambient-secret")

    spec = get_provider("bedrock")
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            spec,
            {"model": "anthropic.claude-3-5-sonnet", "aws_region_name": "us-east-1"},
        )
    assert {"api_key", "aws_access_key_id"} & set(exc.value.fields)

    # Ambient mechanisms are not even offered as fields.
    assert spec.field("aws_profile_name") is None
    assert spec.field("aws_role_name") is None
    assert spec.field("aws_web_identity_token") is None
    with pytest.raises(LLMConfigError) as unknown:
        ConfigValidator(AllowAllGuard()).validate(
            spec,
            {"model": "anthropic.claude-3-5-sonnet", "aws_profile_name": "default"},
        )
    assert "aws_profile_name" in unknown.value.fields


@pytest.mark.parametrize(
    "token_uri",
    [
        "https://169.254.169.254/token",
        "HTTPS://169.254.169.254/token",
        "HtTpS://169.254.169.254/token",
        "  https://169.254.169.254/token  ",
        "\thttps://169.254.169.254/token\n",
    ],
)
def test_vertex_credentials_reject_a_private_token_uri(token_uri):
    guard = NetworkBaseUrlGuard(allowed_hosts=[])
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(guard).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
                "vertex_credentials": _service_account_json(token_uri=token_uri),
            },
        )
    assert "vertex_credentials" in exc.value.fields


def test_missing_token_uri_is_rejected_despite_other_urls():
    document = _service_account()
    del document["token_uri"]
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
                "vertex_credentials": json.dumps(document),
            },
        )
    assert exc.value.fields == {
        "vertex_credentials": "Credential JSON must include token_uri."
    }


def test_mixed_case_embedded_url_is_rejected():
    guard = NetworkBaseUrlGuard(allowed_hosts=[])
    document = _service_account(
        token_uri="https://8.8.8.8/token",
        auth_uri="HtTpS://169.254.169.254/auth",
    )
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(guard).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
                "vertex_credentials": json.dumps(document),
            },
        )
    assert "vertex_credentials" in exc.value.fields


def test_vertex_credentials_reject_unsupported_types():
    with pytest.raises(LLMConfigError) as exc:
        ConfigValidator(AllowAllGuard()).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
                "vertex_credentials": _service_account_json(
                    token_uri="https://oauth2.googleapis.com/token",
                    credential_type="external_account",
                ),
            },
        )
    assert exc.value.fields == {"vertex_credentials": "Unsupported credential type."}


def test_credential_document_urls_are_all_guarded():
    seen = []

    class RecordingGuard:
        def validate(self, url, *, field="api_base"):
            seen.append((field, url))

    ConfigValidator(RecordingGuard()).validate(
        get_provider("vertex_ai"),
        {
            "model": "gemini-3.8-flash",
            "vertex_project": "p",
            "vertex_location": "us-central1",
            "vertex_credentials": _service_account_json(
                "https://oauth2.googleapis.com/token"
            ),
        },
    )
    assert ("vertex_credentials", "https://oauth2.googleapis.com/token") in seen
    assert (
        "vertex_credentials",
        "https://accounts.google.com/o/oauth2/auth",
    ) in seen


def test_stored_bedrock_with_only_ambient_env_is_rejected(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIAAMBIENT")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "ambient-secret")
    with pytest.raises(LLMConfigError):
        ConfigValidator(AllowAllGuard()).check_stored(
            get_provider("bedrock"),
            {"model": "anthropic.claude-3-5-sonnet", "aws_region_name": "us-east-1"},
            "anthropic.claude-3-5-sonnet",
        )
