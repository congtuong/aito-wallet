"""Single LiteLLM model-construction adapter for every provider."""

from __future__ import annotations

from typing import Any

from agno.models.litellm.chat import LiteLLM

from courtpay_agents.agent.llm.domain import UserLLMConfig

# Fields with a dedicated slot on the Agno LiteLLM model.
_TOP_LEVEL_FIELDS = frozenset({"api_key", "api_base"})
# Never forwarded: the model id (the Agno model slot) and the deployment name
# (used to build the Azure model id, not a completion kwarg).
_IGNORED_FIELDS = frozenset({"model", "deployment"})
# Names stored by the pre-catalog rows; the runtime fields use LiteLLM's names.
_LEGACY_ALIASES = {
    "service_account_json": "vertex_credentials",
    "project": "vertex_project",
    "location": "vertex_location",
}


def normalise_model_id(config: UserLLMConfig) -> str:
    """Return the LiteLLM-routed model id for a stored configuration."""
    model = config.model.strip()
    provider = config.provider
    lowered = model.lower()

    if provider in {"custom_openai", "openai_like"}:
        # LiteLLM has no ``custom_openai`` provider: a bare model id fails
        # with "LLM Provider NOT provided". An OpenAI-compatible endpoint is
        # routed through the openai adapter with the stored api_base.
        if lowered.startswith("openai/"):
            return model
        return f"openai/{model}"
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


def _request_params(config: UserLLMConfig) -> dict[str, Any]:
    """Every stored provider field becomes a LiteLLM completion kwarg.

    LiteLLM's provider metadata lists the kwargs each provider reads
    (``aws_*``, ``vertex_*``, ``project_id``, ``tenant_id``, …), so the
    connection fields are forwarded by name — no per-provider branch. Keys
    with a dedicated slot on the Agno model (``api_key``, ``api_base``) and
    dashboard-only keys stay out.
    """
    params: dict[str, Any] = {
        # Agno always sends temperature/top_p, and reasoning-only models
        # (gpt-5/gpt-6, o-series, deepseek-reasoner) reject them with
        # UnsupportedParamsError. ``drop_params`` lets LiteLLM drop only the
        # params the selected model does not accept.
        "drop_params": True,
    }
    merged = {**config.config, **config.credentials}
    for key, value in merged.items():
        if key in _TOP_LEVEL_FIELDS or key in _IGNORED_FIELDS or not value:
            continue
        params[_LEGACY_ALIASES.get(key, key)] = value
    return params


class LiteLLMModelFactory:
    """Build the Agno model through LiteLLM's single adapter."""

    def build(self, config: UserLLMConfig) -> LiteLLM:
        params = _request_params(config)
        return LiteLLM(
            id=normalise_model_id(config),
            api_key=config.credentials.get("api_key"),
            api_base=config.config.get("api_base"),
            request_params=params,
        )
