"""Azure OpenAI provider via LiteLLM.

Routes model id as `azure/<deployment>` so LiteLLM dispatches against the
configured Azure endpoint. LiteLLM honours AZURE_API_KEY / AZURE_API_BASE /
AZURE_API_VERSION env vars; we pass explicit values from settings so the
deployment is independent of the active shell.
"""
from __future__ import annotations

import os

import litellm

from agno.models.litellm.chat import LiteLLM

from courtpay_agents.agent.providers.registry import register_provider
from courtpay_agents.config import settings

# Azure reasoning models (e.g. gpt-6-luna) reject sampling params unless
# reasoning_effort is explicit. drop_params=True makes litellm silently
# discard unsupported params from caller payloads, so our prompt defaults work.
litellm.drop_params = True


def _resolve_deployment() -> str:
    """The configured Azure deployment name."""
    return settings.AZURE_OPENAI_DEPLOYMENT or os.getenv(
        "AZURE_OPENAI_DEPLOYMENT", "gpt-5.6-luna"
    )


def _resolve_endpoint() -> str | None:
    """The configured Azure endpoint."""
    return settings.AZURE_OPENAI_ENDPOINT or os.getenv("AZURE_OPENAI_ENDPOINT")


def _resolve_api_version() -> str:
    """The configured Azure API version."""
    return settings.AZURE_OPENAI_API_VERSION or os.getenv(
        "AZURE_OPENAI_API_VERSION", "2024-12-01-preview"
    )


def _resolve_api_key(api_key: str | None) -> str | None:
    """The API key: caller-supplied, then settings, then environment."""
    return (
        api_key
        or settings.AZURE_OPENAI_API_KEY
        or os.getenv("AZURE_OPENAI_API_KEY")
    )


def _build_model_id(model_id: str | None, deployment: str) -> str:
    """The LiteLLM-style model id for the given deployment."""
    # If caller passed a bare deployment, upgrade to the LiteLLM-style id.
    if model_id and not model_id.startswith("azure/"):
        return f"azure/{model_id}"
    if model_id:
        return model_id
    return f"azure/{deployment}"


@register_provider("azure")
class AzureOpenAIProvider:
    """Azure OpenAI via LiteLLM (model id = 'azure/<deployment>')."""

    def create_model(self, model_id: str | None = None, api_key: str | None = None) -> LiteLLM:
        """Create a LiteLLM-backed Azure OpenAI model.

        Args:
            model_id: Deployment name or full 'azure/<deployment>' id. If a
                deployment name is supplied (no 'azure/' prefix) we prepend
                it so LiteLLM routes to Azure.
            api_key: API key (falls back to AZURE_OPENAI_API_KEY env var
                and then settings).

        Returns:
            LiteLLM model instance bound to the configured Azure endpoint.
        """
        deployment = _resolve_deployment()
        endpoint = _resolve_endpoint()
        api_version = _resolve_api_version()
        key = _resolve_api_key(api_key)

        # LiteLLM does not accept an api_version kwarg; it picks the version
        # from the AZURE_API_VERSION environment variable (or default).
        os.environ["AZURE_API_VERSION"] = api_version

        full_id = _build_model_id(model_id, deployment)

        return LiteLLM(
            id=full_id,
            api_key=key,
            api_base=endpoint,
        )
