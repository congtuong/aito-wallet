"""MemoryManager — high-level orchestrator for CortexMem."""

from typing import Any

from cortexmem.base import DecayProfile, Embedder, VectorDocument, VectorStore
from cortexmem.decay import DecayEngine
from cortexmem.engram import EngramBuilder
from cortexmem.ghost import GhostBuilder
from cortexmem.retriever import Retriever


class MemoryManager:
    """Orchestrate ingestion, retrieval, consolidation, and forgetting."""

    def __init__(
        self,
        vector_store: VectorStore,
        embedder: Embedder,
    ) -> None:
        self._store = vector_store
        self._embedder = embedder
        self._retriever = Retriever(vector_store)

    async def ingest(
        self,
        run_data: dict[str, Any],
        member_id: str,
        tenant_id: str,
        llm_extract: Any | None = None,
    ) -> None:
        """Build engram from run and store across all channels."""
        engram = await EngramBuilder.build(run_data, member_id, tenant_id, llm_extract=llm_extract)
        docs = EngramBuilder.to_documents(engram)

        # Embed semantic and episodic content
        texts_to_embed: list[str] = []
        doc_indices: list[int] = []
        for i, doc in enumerate(docs):
            if not doc["embedding"]:
                texts_to_embed.append(doc["content"])
                doc_indices.append(i)

        if texts_to_embed:
            embeddings = await self._embedder.embed_batch(texts_to_embed)
            for idx, emb in zip(doc_indices, embeddings):
                docs[idx]["embedding"] = emb

        # Store per collection
        collection_map = {
            "procedural": "cortex_procedural",
            "semantic": "cortex_semantic",
            "episodic": "cortex_episodic",
        }

        for doc in docs:
            channel = doc["metadata"]["channel"]
            collection = collection_map.get(channel)
            if collection:
                vector_doc = VectorDocument(
                    id=doc["id"],
                    content=doc["content"],
                    metadata=doc["metadata"],
                    embedding=doc["embedding"],
                )
                await self._store.add_documents([vector_doc], collection)

    async def ingest_ghost(
        self,
        session_id: str,
        member_id: str,
        tenant_id: str,
        failure_tool: dict[str, Any],
        recovery_tools: list[dict[str, Any]],
        ghost_type: str = "retry",
    ) -> None:
        """Store a GhostMemory for failure→recovery pattern."""
        ghost = GhostBuilder.build(
            session_id=session_id,
            member_id=member_id,
            tenant_id=tenant_id,
            failure_tool=failure_tool,
            recovery_tools=recovery_tools,
            ghost_type=ghost_type,
        )
        doc = GhostBuilder.to_document(ghost)

        # Embed ghost content
        embedding = await self._embedder.embed(doc["content"])
        vector_doc = VectorDocument(
            id=doc["id"],
            content=doc["content"],
            metadata=doc["metadata"],
            embedding=embedding,
        )
        await self._store.add_documents([vector_doc], "cortex_ghosts")

    async def retrieve(
        self,
        query: str,
        member_id: str,
        tenant_id: str,
        query_type: str | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant memories for a query."""
        query_embedding = await self._embedder.embed(query)
        return await self._retriever.retrieve(
            query_embedding=query_embedding,
            member_id=member_id,
            tenant_id=tenant_id,
            query_type=query_type,
            k=k,
        )

    async def consolidate(
        self,
        member_id: str,
        tenant_id: str,
    ) -> None:
        """Lightweight consolidation: prune decayed memories.

        Heavy consolidation (skill extraction, myth-making) happens in DreamPhase.
        """
        # Placeholder: heavy work deferred to dream phase
        pass

    async def prune(
        self,
        member_id: str,
        tenant_id: str,
        threshold: float = 0.1,
        k: int = 1000,
    ) -> int:
        """Delete decayed memories across all engram collections.

        Args:
            member_id: Member scope.
            tenant_id: Tenant scope.
            threshold: Decay score below which memories are deleted.
            k: Max documents to scan per collection.

        Returns:
            Number of documents deleted.
        """
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        collection_map = {
            "procedural": "cortex_procedural",
            "semantic": "cortex_semantic",
            "episodic": "cortex_episodic",
        }
        total_deleted = 0

        for query_type, collection in collection_map.items():
            try:
                results = await self.retrieve(
                    query="*",
                    member_id=member_id,
                    tenant_id=tenant_id,
                    query_type=query_type,
                    k=k,
                )
            except Exception:
                continue

            for doc in results:
                created_at_str = doc.get("metadata", {}).get("created_at")
                if not created_at_str:
                    continue
                try:
                    created_at = datetime.fromisoformat(created_at_str)
                    profile_str = doc.get("metadata", {}).get(
                        "decay_profile", DecayProfile.EPISODIC.value
                    )
                    profile = DecayProfile(profile_str)
                    score = DecayEngine.compute_decay_score(created_at, profile, now)
                    if score < threshold:
                        await self._store.delete_by_id(collection, doc["id"])
                        total_deleted += 1
                except (ValueError, TypeError):
                    continue

        return total_deleted

    async def forget(
        self,
        fact_id: str,
        collection: str | None = None,
    ) -> None:
        """Explicitly delete a memory document by id.

        If collection is not provided, attempts deletion from all known collections.
        """
        collections = [collection] if collection else [
            "cortex_procedural",
            "cortex_semantic",
            "cortex_episodic",
            "cortex_skills",
            "cortex_recovery",
            "cortex_ghosts",
        ]
        for coll in collections:
            try:
                await self._store.delete_by_id(coll, fact_id)
            except Exception:
                pass

    async def ensure_collections(self, vector_size: int = 1536) -> None:
        """Create all CortexMem collections if they don't exist."""
        # Procedural uses 16-dim behavior_vector (hashed tool fingerprint)
        # All others use text embeddings (1536-dim for OpenAI text-embedding-3-small)
        collection_sizes = {
            "cortex_procedural": 16,
            "cortex_semantic": vector_size,
            "cortex_episodic": vector_size,
            "cortex_skills": vector_size,
            "cortex_recovery": vector_size,
            "cortex_ghosts": vector_size,
        }
        for collection, size in collection_sizes.items():
            await self._store.ensure_collection(collection, size)
