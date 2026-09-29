"""Query-adaptive retrieval with decay reranking."""

import math
from datetime import datetime, timezone
from typing import Any

from cortexmem.base import DecayProfile, VectorStore
from cortexmem.decay import DecayEngine


class QueryRouter:
    """FileGramOS-inspired adaptive retrieval router."""

    COLLECTION_MAP: dict[str, list[str]] = {
        "procedural": ["cortex_procedural"],
        "semantic": ["cortex_semantic"],
        "episodic": ["cortex_episodic"],
        "skill": ["cortex_skills"],
        "recovery": ["cortex_recovery"],
        "ghost": ["cortex_ghosts"],
    }

    @classmethod
    def route(cls, query_type: str | None) -> list[str]:
        """Map query type to collection(s)."""
        if query_type is None:
            return ["cortex_semantic", "cortex_episodic", "cortex_procedural"]
        return cls.COLLECTION_MAP.get(query_type, ["cortex_semantic", "cortex_episodic"])

    @classmethod
    def is_ghost_query(cls, query_type: str | None) -> bool:
        return query_type == "ghost"


class Retriever:
    """Retrieve and rerank documents from vector store."""

    GHOST_BOOST = 0.2
    DEFAULT_LAMBDA = 0.75  # relevance weight in MMR

    def __init__(self, vector_store: VectorStore) -> None:
        self._store = vector_store

    async def retrieve(
        self,
        query_embedding: list[float],
        member_id: str,
        tenant_id: str,
        query_type: str | None = None,
        k: int = 5,
        apply_decay: bool = True,
        apply_mmr: bool = False,
    ) -> list[dict[str, Any]]:
        """Retrieve documents across relevant collections."""
        collections = QueryRouter.route(query_type)
        is_ghost = QueryRouter.is_ghost_query(query_type)

        all_results: list[dict[str, Any]] = []
        for collection in collections:
            results = await self._store.search(
                query=query_embedding,
                collection=collection,
                filter={"member_id": member_id, "tenant_id": tenant_id},
                k=k * 2,  # over-fetch for reranking
            )
            for r in results:
                doc = {
                    "id": r.id,
                    "content": r.content,
                    "metadata": r.metadata,
                    "embedding": r.embedding,
                    "collection": collection,
                    "score": 1.0,  # base score; qdrant local doesn't give scores easily
                }
                all_results.append(doc)

        # Score by cosine similarity to query
        for doc in all_results:
            if doc["embedding"]:
                doc["score"] = self._cosine_sim(query_embedding, doc["embedding"])

        # Ghost boost
        if is_ghost:
            for doc in all_results:
                doc["score"] = min(1.0, doc["score"] + self.GHOST_BOOST)

        # Decay rerank
        if apply_decay:
            all_results = self._apply_decay_rerank(all_results)

        # MMR diversity
        if apply_mmr and len(all_results) > k:
            all_results = self._mmr_select(all_results, query_embedding, k, lambda_param=self.DEFAULT_LAMBDA)

        # Sort by score and take top k
        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:k]

    @staticmethod
    def _cosine_sim(a: list[float], b: list[float]) -> float:
        if not a or not b:
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    @staticmethod
    def _apply_decay_rerank(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        for doc in docs:
            profile_str = doc["metadata"].get("decay_profile", DecayProfile.EPISODIC.value)
            try:
                profile = DecayProfile(profile_str)
            except ValueError:
                profile = DecayProfile.EPISODIC
            created_at_str = doc["metadata"].get("created_at")
            if created_at_str:
                try:
                    created_at = datetime.fromisoformat(created_at_str)
                    decay_score = DecayEngine.compute_decay_score(created_at, profile, now)
                    doc["score"] = doc["score"] * decay_score
                except (ValueError, TypeError):
                    pass
        return docs

    @staticmethod
    def _mmr_select(
        docs: list[dict[str, Any]],
        query_embedding: list[float],
        k: int,
        lambda_param: float,
    ) -> list[dict[str, Any]]:
        """Maximal Marginal Relevance selection."""
        selected: list[dict[str, Any]] = []
        remaining = list(docs)

        while len(selected) < k and remaining:
            best_doc = None
            best_score = -float("inf")
            for doc in remaining:
                rel = Retriever._cosine_sim(query_embedding, doc.get("embedding", []))
                div = 0.0
                if selected:
                    div = max(
                        Retriever._cosine_sim(doc.get("embedding", []), s.get("embedding", []))
                        for s in selected
                    )
                mmr_score = lambda_param * rel - (1 - lambda_param) * div
                if mmr_score > best_score:
                    best_score = mmr_score
                    best_doc = doc

            if best_doc:
                selected.append(best_doc)
                remaining.remove(best_doc)
            else:
                break

        return selected
