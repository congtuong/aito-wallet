"""Core abstractions for CortexMem memory framework."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from pydantic import BaseModel


class DecayProfile(str, Enum):
    """Biologically-inspired memory decay profiles."""

    EPISODIC = "episodic"      # 7-day half-life
    SEMANTIC = "semantic"      # 69-day half-life
    PROCEDURAL = "procedural"  # 693-day half-life
    PERMANENT = "permanent"    # no decay
    GHOST = "ghost"            # 693-day half-life (extremely durable)


class VectorDocument(BaseModel):
    """A single document stored in a vector collection."""

    id: str
    content: str
    metadata: dict[str, Any] = {}
    embedding: list[float]


class VectorStore(ABC):
    """Abstract vector store backend."""

    @abstractmethod
    async def add_documents(self, docs: list[VectorDocument], collection: str) -> None:
        """Add documents to a collection."""

    @abstractmethod
    async def search(
        self,
        query: list[float],
        collection: str,
        filter: dict[str, Any] | None = None,
        k: int = 3,
    ) -> list[VectorDocument]:
        """Search for similar documents in a collection."""

    @abstractmethod
    async def ensure_collection(self, collection: str, vector_size: int) -> None:
        """Create collection if it doesn't exist."""

    @abstractmethod
    async def delete_collection(self, collection: str) -> None:
        """Delete a collection."""

    @abstractmethod
    async def delete_by_id(self, collection: str, doc_id: str) -> None:
        """Delete a document by id from a collection."""

    async def list_recent(
        self,
        collection: str,
        filter: dict[str, Any] | None = None,
        limit: int = 1000,
    ) -> list[VectorDocument]:
        """List documents in a collection, newest first.

        Default implementation falls back to an empty list — backends that
        support scroll/iterate (Qdrant) override this for prune/dream use.
        """
        return []


class Embedder(ABC):
    """Abstract text embedder."""

    @abstractmethod
    async def embed(self, text: str) -> list[float]:
        """Embed a single text."""

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts."""
