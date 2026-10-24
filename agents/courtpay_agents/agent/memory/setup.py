"""CourtPay-specific CortexMem setup.

The memory layer used to require an OpenAI key: without one the manager
and the extractor were ``None``, so the assistant had no memory at all
("Recalled from user_profile: None") while the system prompt still
advertised personalization.

This account runs on Azure OpenAI, so the embedder and the extractor are
wired to Azure through LiteLLM — the same client the chat model uses.
"""

import os
from functools import lru_cache

import litellm

from cortexmem import (
    Embedder,
    FileUserProfileStore,
    LLMExtractor,
    MemoryManager,
    QdrantVectorStore,
    UserProfileStore,
)

from courtpay_agents.config import settings


class LiteLLMWrapper:
    """Thin wrapper around LiteLLM for the LLMExtractor protocol."""

    def __init__(self, model: str) -> None:
        self._model = model
        self._api_key = settings.AZURE_OPENAI_API_KEY or settings.OPENAI_API_KEY
        self._api_base = settings.AZURE_OPENAI_ENDPOINT

    async def generate(self, prompt: str) -> str:
        response = await litellm.acompletion(
            model=self._model,
            api_key=self._api_key,
            api_base=self._api_base,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500,
        )
        return response.choices[0].message.content or ""


class LiteLLMEmbedder(Embedder):
    """Embedder backed by the configured provider (Azure by default)."""

    def __init__(self, model: str) -> None:
        self._model = model
        self._api_key = settings.AZURE_OPENAI_API_KEY or settings.OPENAI_API_KEY
        self._api_base = settings.AZURE_OPENAI_ENDPOINT

    async def embed(self, text: str) -> list[float]:
        vectors = await self.embed_batch([text])
        return vectors[0] if vectors else []

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = await litellm.aembedding(
            model=self._model,
            api_key=self._api_key,
            api_base=self._api_base,
            input=texts,
        )
        return [item["embedding"] for item in response.data]


# LiteLLM reads the Azure API version from the environment when it builds
# the embeddings URL, so it has to be set before the first call.
os.environ.setdefault(
    "AZURE_API_VERSION",
    settings.AZURE_OPENAI_API_VERSION or "2024-12-01-preview",
)


def _embedding_model() -> str:
    """The embedding model id, routed to the configured provider."""
    deployment = settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT
    provider = settings.LLM_PROVIDER
    if provider == "azure":
        return f"azure/{deployment}"
    return deployment


def _has_embedding_credentials() -> bool:
    return bool(settings.AZURE_OPENAI_API_KEY or settings.OPENAI_API_KEY)


@lru_cache
def get_memory_manager() -> MemoryManager | None:
    """Singleton MemoryManager for CourtPay.

    Returns None when no embedding credentials are configured — the chat
    must never break because the memory backend is missing.
    """
    if not _has_embedding_credentials():
        return None

    store = QdrantVectorStore(location=settings.QDRANT_URL)
    embedder = LiteLLMEmbedder(_embedding_model())
    return MemoryManager(vector_store=store, embedder=embedder)


@lru_cache
def get_llm_extractor() -> LLMExtractor | None:
    """Singleton LLMExtractor for semantic/skill extraction."""
    if not _has_embedding_credentials():
        return None

    wrapper = LiteLLMWrapper(settings.LLM_MODEL or "gpt-4o-mini")
    return LLMExtractor(wrapper)


@lru_cache
def get_profile_store() -> UserProfileStore:
    """Singleton UserProfileStore (Hermes USER.md analog).

    Backend chosen via PROFILE_BACKEND env var:
      - "postgres" (default, prod): PostgresUserProfileStore, one row per user_id.
        Multi-replica safe, transactional, backup included.
      - "file" (test/dev): FileUserProfileStore, one JSON file per user_id.
        Simpler, no DB roundtrip, but breaks if agents runs multi-replica.

    Keyed by authenticated user_id (not member_id) — a member must register
    as a user to use the agent. The profile tracks the user's habits across
    sessions, independent of which member they're acting as in a given tenant.
    """
    backend = settings.PROFILE_BACKEND.lower()
    if backend == "file":
        return FileUserProfileStore(settings.PROFILE_BASE_PATH)
    if backend == "postgres":
        # Local import to avoid requiring the DB at module import time (tests).
        from courtpay_agents.database import async_session_maker
        from courtpay_agents.models.user_skill_profile import UserSkillProfile
        from cortexmem import PostgresUserProfileStore

        # The row class is passed in, not imported by cortexmem: the
        # package stays independent of the service that owns the database.
        return PostgresUserProfileStore(async_session_maker, UserSkillProfile)
    raise ValueError(
        f"Unknown PROFILE_BACKEND: {settings.PROFILE_BACKEND!r}. Use 'file' or 'postgres'."
    )
