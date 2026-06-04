"""Qdrant vector store implementation for CortexMem."""

import asyncio
import uuid
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from cortexmem.base import VectorDocument, VectorStore


def _retry_async(max_attempts: int = 3, base_delay: float = 0.5):
    """Decorator for exponential-backoff retry on async methods."""

    def wrapper(coro):
        async def inner(self, *args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await coro(self, *args, **kwargs)
                except Exception as exc:
                    last_exc = exc
                    if attempt >= max_attempts:
                        raise last_exc
                    await asyncio.sleep(base_delay * (2 ** (attempt - 1)))
            raise last_exc  # type: ignore[misc]

        return inner

    return wrapper


class QdrantVectorStore(VectorStore):
    """Qdrant-backed vector store with in-memory or remote support."""

    def __init__(self, location: str = ":memory:", **kwargs: Any) -> None:
        """Initialize Qdrant client.

        Args:
            location: ":memory:" for in-memory, or URL for remote.
            **kwargs: Additional args passed to AsyncQdrantClient.
        """
        self._client = AsyncQdrantClient(location=location, **kwargs)

    @_retry_async(max_attempts=3, base_delay=0.5)
    async def add_documents(self, docs: list[VectorDocument], collection: str) -> None:
        if not docs:
            return

        points = []
        for doc in docs:
            point_id = self._to_uuid(doc.id)
            points.append(
                PointStruct(
                    id=point_id,
                    vector=doc.embedding,
                    payload={
                        "content": doc.content,
                        "_original_id": doc.id,
                        **doc.metadata,
                    },
                )
            )
        await self._client.upsert(collection_name=collection, points=points)

    @_retry_async(max_attempts=3, base_delay=0.5)
    async def search(
        self,
        query: list[float],
        collection: str,
        filter: dict[str, Any] | None = None,
        k: int = 3,
    ) -> list[VectorDocument]:
        qdrant_filter = self._build_filter(filter) if filter else None

        try:
            response = await self._client.query_points(
                collection_name=collection,
                query=query,
                limit=k,
                query_filter=qdrant_filter,
                with_payload=True,
                with_vectors=True,
            )
        except Exception:
            # Collection may not exist
            return []

        return [
            VectorDocument(
                id=r.payload.get("_original_id", str(r.id)),
                content=r.payload.get("content", ""),
                metadata={
                    k: v
                    for k, v in r.payload.items()
                    if k not in ("content", "_original_id")
                },
                embedding=r.vector if isinstance(r.vector, list) else [],
            )
            for r in response.points
        ]

    @_retry_async(max_attempts=3, base_delay=0.5)
    async def ensure_collection(self, collection: str, vector_size: int) -> None:
        exists = await self._client.collection_exists(collection)
        if not exists:
            await self._client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    async def delete_collection(self, collection: str) -> None:
        try:
            await self._client.delete_collection(collection_name=collection)
        except Exception:
            pass

    @_retry_async(max_attempts=3, base_delay=0.5)
    async def delete_by_id(self, collection: str, doc_id: str) -> None:
        try:
            point_id = self._to_uuid(doc_id)
            await self._client.delete(
                collection_name=collection,
                points_selector=[point_id],
            )
        except Exception:
            pass

    @staticmethod
    def _build_filter(metadata_filter: dict[str, Any]) -> Filter:
        conditions = [
            FieldCondition(key=key, match=MatchValue(value=value))
            for key, value in metadata_filter.items()
        ]
        return Filter(must=conditions)

    @staticmethod
    def _to_uuid(value: str) -> uuid.UUID:
        """Convert string to UUID, generating one if not valid."""
        try:
            return uuid.UUID(value)
        except ValueError:
            # Deterministic UUID from string hash
            return uuid.uuid5(uuid.NAMESPACE_DNS, value)
