"""Single LiteLLM model-construction adapter for every provider."""

from __future__ import annotations

from agno.models.litellm.chat import LiteLLM

from courtpay_agents.agent.llm.domain import UserLLMConfig


def normalise_model_id(config: UserLLMConfig) -> str:
    """Return the LiteLLM-routed model id for a stored configuration."""
    model = config.model.strip()
    provider = config.provider
    lowered = model.lower()

    if provider in {"custom_openai", "openai_like"}:
        return model
    if provider == "azure":
        if lowered.startswith("azure/"):
            return model
        deployment = config.config.get("deployment") or model
        return f"azure/{deployment}"
    if provider == "bedrock" and not lowered.startswith("bedrock/"):
        return f"bedrock/{model}"
    if provider == "vertex_ai" and not lowered.startswith("vertex_ai/"):
        return f"vertex_ai/{model}"
    if lowered.startswith(f"{provider.lower()}/"):
        return model
    return f"{provider}/{model}"


def _request_params(config: UserLLMConfig) -> dict[str, str]:
    """Provider-specific LiteLLM kwargs, never arbitrary user keys."""
    values = config.config
    provider = config.provider
    params: dict[str, str] = {}

    if provider == "azure":
        if values.get("api_version"):
            params["api_version"] = values["api_version"]
    elif provider == "bedrock":
        for key in (
            "aws_access_key_id",
            "aws_secret_access_key",
            "aws_region_name",
        ):
            if config.credentials.get(key) or values.get(key):
                params[key] = config.credentials.get(key) or values[key]
    elif provider == "vertex_ai":
        for env_name, field_name in (
            ("vertex_credentials", "service_account_json"),
            ("vertex_project", "project"),
            ("vertex_location", "location"),
        ):
            if config.credentials.get(field_name) or values.get(field_name):
                params[env_name] = config.credentials.get(field_name) or values[field_name]

    return params


class LiteLLMModelFactory:
    """Build the Agno model through LiteLLM's single adapter."""

    def build(self, config: UserLLMConfig) -> LiteLLM:
        params = _request_params(config)
        return LiteLLM(
            id=normalise_model_id(config),
            api_key=config.credentials.get("api_key"),
            api_base=config.config.get("api_base"),
            request_params=params or None,
        )
