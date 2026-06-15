"""CourtPay-specific CortexMem setup."""

from functools import lru_cache

from openai import AsyncOpenAI

from cortexmem.manager import MemoryManager
from cortexmem.stores.qdrant import QdrantVectorStore
from cortexmem.embedders.openai import OpenAIEmbedder
from cortexmem.llm_extract import LLMExtractor
from cortexmem.profile_store import FileUserProfileStore, UserProfileStore

from app.config import settings


class _OpenAIWrapper:
    """Thin wrapper around AsyncOpenAI for LLMExtractor protocol."""

    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o-mini") -> None:
        self._client = client
        self._model = model

    async def generate(self, prompt: str) -> str:
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500,
        )
        return response.choices[0].message.content or ""


@lru_cache
def get_memory_manager() -> MemoryManager | None:
    """Singleton MemoryManager for CourtPay.

    Returns None if OpenAI API key is not configured.
    """
    if not settings.OPENAI_API_KEY:
        return None

    store = QdrantVectorStore(location=settings.QDRANT_URL)
    embedder = OpenAIEmbedder(api_key=settings.OPENAI_API_KEY)
    return MemoryManager(vector_store=store, embedder=embedder)


@lru_cache
def get_llm_extractor() -> LLMExtractor | None:
    """Singleton LLMExtractor for semantic/skill extraction."""
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    wrapper = _OpenAIWrapper(client, model=settings.LLM_MODEL or "gpt-4o-mini")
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
        from app.database import async_session_maker
        from cortexmem.profile_store_pg import PostgresUserProfileStore
        return PostgresUserProfileStore(async_session_maker)
    raise ValueError(
        f"Unknown PROFILE_BACKEND: {settings.PROFILE_BACKEND!r}. Use 'file' or 'postgres'."
    )
