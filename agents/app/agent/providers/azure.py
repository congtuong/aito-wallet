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

from app.agent.providers.registry import register_provider
from app.config import settings

# Azure reasoning models (e.g. gpt-6-luna) reject sampling params unless
# reasoning_effort is explicit. drop_params=True makes litellm silently
# discard unsupported params from caller payloads, so our prompt defaults work.
litellm.drop_params = True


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
        deployment = settings.AZURE_OPENAI_DEPLOYMENT or os.getenv(
            "AZURE_OPENAI_DEPLOYMENT", "gpt-5.6-luna"
        )
        endpoint = (
            settings.AZURE_OPENAI_ENDPOINT
            or os.getenv("AZURE_OPENAI_ENDPOINT")
        )
        api_version = (
            settings.AZURE_OPENAI_API_VERSION
            or os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
        )
        key = (
            api_key
            or settings.AZURE_OPENAI_API_KEY
            or os.getenv("AZURE_OPENAI_API_KEY")
        )

        # LiteLLM does not accept an api_version kwarg; it picks the version
        # from the AZURE_API_VERSION environment variable (or default).
        os.environ["AZURE_API_VERSION"] = api_version

        # If caller passed a bare deployment, upgrade to the LiteLLM-style id.
        if model_id and not model_id.startswith("azure/"):
            full_id = f"azure/{model_id}"
        elif model_id:
            full_id = model_id
        else:
            full_id = f"azure/{deployment}"

        return LiteLLM(
            id=full_id,
            api_key=key,
            api_base=endpoint,
        )
