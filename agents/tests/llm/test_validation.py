import pytest

from courtpay_agents.agent.llm.catalog import get_provider
from courtpay_agents.agent.llm.domain import LLMConfigError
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
        ConfigValidator(AllowAllGuard()).validate(get_provider("openai"), {"model": "gpt-4o"})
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
                "service_account_json": "not-json",
                "project": "p",
            },
        )
    assert "service_account_json" in exc.value.fields


def test_api_base_goes_through_the_guard():
    class RejectGuard:
        def validate(self, url, *, field="api_base"):
            raise LLMConfigError("blocked", fields={field: "blocked"})

    with pytest.raises(LLMConfigError):
        ConfigValidator(RejectGuard()).validate(
            get_provider("openai"),
            {"model": "gpt-4o", "api_key": "x", "api_base": "http://169.254.169.254"},
        )
