"""SkillX-inspired skill extraction from engram clusters."""

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
from pydantic import BaseModel
from sklearn.cluster import DBSCAN

from cortexmem.base import DecayProfile, VectorDocument
from cortexmem.retriever import Retriever


class SkillLevel(str):
    """Skill abstraction level."""

    PLANNING = "planning"
    FUNCTIONAL = "functional"
    ATOMIC = "atomic"


class SkillUnit(BaseModel):
    """Extracted reusable skill."""

    id: str
    level: str
    name: str
    trigger: str
    workflow: str
    tools: list[str]
    confidence: float
    extracted_from: list[str]
    tenant_id: str
    created_at: datetime
    decay_profile: DecayProfile = DecayProfile.PROCEDURAL


class SkillExtractor:
    """Extract skills from clustered successful engrams."""

    SIMILARITY_THRESHOLD = 0.95
    DBSCAN_EPS = 0.1
    DBSCAN_MIN_SAMPLES = 2

    def __init__(self, retriever: Retriever, embedder: Any) -> None:
        self._retriever = retriever
        self._embedder = embedder

    async def extract_skills(
        self,
        member_id: str,
        tenant_id: str,
        k: int = 50,
    ) -> list[SkillUnit]:
        """Run full SkillX pipeline and return new skills."""
        # 1. Collect successful engrams
        engrams = await self._collect_engrams(member_id, tenant_id, k)
        if len(engrams) < self.DBSCAN_MIN_SAMPLES:
            return []

        # 2. Cluster behavior vectors
        clusters = self._cluster_engrams(engrams)

        # 3. Extract skills from clusters
        new_skills: list[SkillUnit] = []
        for cluster_docs in clusters:
            skill = self._extract_skill_from_cluster(cluster_docs, tenant_id)
            if skill:
                new_skills.append(skill)

        # 4. Deduplicate against existing skills
        unique_skills = await self._deduplicate_skills(new_skills, tenant_id)

        # 5. Store new skills
        for skill in unique_skills:
            await self._store_skill(skill)

        return unique_skills

    async def _collect_engrams(
        self,
        member_id: str,
        tenant_id: str,
        k: int,
    ) -> list[dict[str, Any]]:
        """Retrieve successful procedural + episodic memories."""
        # Use a neutral query embedding to get recent memories
        query_embedding = await self._embedder.embed("success")
        procedural = await self._retriever.retrieve(
            query_embedding=query_embedding,
            member_id=member_id,
            tenant_id=tenant_id,
            query_type="procedural",
            k=k,
            apply_decay=False,
        )
        episodic = await self._retriever.retrieve(
            query_embedding=query_embedding,
            member_id=member_id,
            tenant_id=tenant_id,
            query_type="episodic",
            k=k,
            apply_decay=False,
        )
        # Merge and filter successful ones
        merged = procedural + episodic
        successful = []
        for doc in merged:
            meta = doc.get("metadata", {})
            if meta.get("channel") == "procedural":
                payload = json.loads(doc.get("content", "{}"))
                if payload.get("outcome") == "success":
                    successful.append(doc)
            elif meta.get("channel") == "episodic":
                payload = json.loads(doc.get("content", "{}"))
                if payload.get("success") is True:
                    successful.append(doc)
        return successful

    def _cluster_engrams(
        self,
        docs: list[dict[str, Any]],
    ) -> list[list[dict[str, Any]]]:
        """DBSCAN cluster on behavior vectors."""
        vectors = []
        valid_docs = []
        for doc in docs:
            emb = doc.get("embedding")
            if emb and len(emb) > 0:
                vectors.append(emb)
                valid_docs.append(doc)

        if len(vectors) < self.DBSCAN_MIN_SAMPLES:
            return []

        X = np.array(vectors, dtype=np.float32)
        clustering = DBSCAN(eps=self.DBSCAN_EPS, min_samples=self.DBSCAN_MIN_SAMPLES, metric="cosine").fit(X)
        labels = clustering.labels_

        clusters: dict[int, list[dict[str, Any]]] = {}
        for doc, label in zip(valid_docs, labels):
            if label == -1:
                continue  # noise
            clusters.setdefault(label, []).append(doc)

        return list(clusters.values())

    def _extract_skill_from_cluster(
        self,
        docs: list[dict[str, Any]],
        tenant_id: str,
    ) -> SkillUnit | None:
        """Generate a SkillUnit from a cluster of similar engrams."""
        if not docs:
            return None

        # Gather tool sequences from episodic docs
        tool_names: list[str] = []
        session_ids: list[str] = []
        for doc in docs:
            meta = doc.get("metadata", {})
            session_ids.append(meta.get("session_id", ""))
            if meta.get("channel") == "episodic":
                payload = json.loads(doc.get("content", "{}"))
                tool_names.extend(payload.get("tools_called", []))
            elif meta.get("channel") == "procedural":
                payload = json.loads(doc.get("content", "{}"))
                for name, _fp in payload.get("tool_sequence", []):
                    tool_names.append(name)

        unique_tools = list(dict.fromkeys(tool_names))  # preserve order, dedupe
        if not unique_tools:
            return None

        # Deterministic skill name and trigger
        name = f"workflow_{'_'.join(unique_tools[:3])}"
        trigger = f"When user asks about {unique_tools[0]}"
        workflow = "\n".join(f"{i+1}. Call {t}" for i, t in enumerate(unique_tools))

        return SkillUnit(
            id=f"skill_{name}",
            level=SkillLevel.FUNCTIONAL if len(unique_tools) > 1 else SkillLevel.ATOMIC,
            name=name,
            trigger=trigger,
            workflow=workflow,
            tools=unique_tools,
            confidence=min(1.0, len(docs) * 0.25),
            extracted_from=list(dict.fromkeys(session_ids)),
            tenant_id=tenant_id,
            created_at=datetime.now(timezone.utc),
        )

    async def _deduplicate_skills(
        self,
        skills: list[SkillUnit],
        tenant_id: str,
    ) -> list[SkillUnit]:
        """Remove skills too similar to existing ones in store."""
        if not skills:
            return []

        # Fetch existing skills
        query_embedding = await self._embedder.embed("skill")
        existing = await self._retriever.retrieve(
            query_embedding=query_embedding,
            member_id="",  # skills are tenant-scoped, not member-scoped
            tenant_id=tenant_id,
            query_type="skill",
            k=100,
            apply_decay=False,
        )

        unique: list[SkillUnit] = []
        for skill in skills:
            skill_emb = await self._embedder.embed(skill.workflow)
            is_duplicate = False
            for ex in existing:
                ex_emb = ex.get("embedding", [])
                if ex_emb:
                    sim = self._cosine_sim(skill_emb, ex_emb)
                    if sim >= self.SIMILARITY_THRESHOLD:
                        is_duplicate = True
                        break
            if not is_duplicate:
                unique.append(skill)

        return unique

    async def _store_skill(self, skill: SkillUnit) -> None:
        """Save skill to vector store."""
        embedding = await self._embedder.embed(skill.workflow)
        doc = VectorDocument(
            id=skill.id,
            content=json.dumps(
                {
                    "name": skill.name,
                    "trigger": skill.trigger,
                    "workflow": skill.workflow,
                    "tools": skill.tools,
                    "level": skill.level,
                    "confidence": skill.confidence,
                },
                sort_keys=True,
            ),
            metadata={
                "tenant_id": skill.tenant_id,
                "level": skill.level,
                "channel": "skill",
                "decay_profile": skill.decay_profile.value,
                "created_at": skill.created_at.isoformat(),
            },
            embedding=embedding,
        )
        from cortexmem.stores.qdrant import QdrantVectorStore
        # Use retriever's store
        await self._retriever._store.add_documents([doc], "cortex_skills")

    @staticmethod
    def _cosine_sim(a: list[float], b: list[float]) -> float:
        import math

        if not a or not b:
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)
