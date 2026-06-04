"""Tests for SkillExtractor (TDD)."""

import json

import pytest
import numpy as np

from cortexmem.skill_extractor import SkillExtractor, SkillUnit
from cortexmem.manager import MemoryManager
from cortexmem.stores.qdrant import QdrantVectorStore
from cortexmem.retriever import Retriever


class FakeEmbedder:
    """Deterministic embedder for tests."""

    async def embed(self, text: str) -> list[float]:
        # Hash text to 16-dim deterministic vector
        import hashlib
        h = hashlib.sha256(text.encode()).digest()
        return [(b / 127.5) - 1.0 for b in h[:16]]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed(t) for t in texts]


@pytest.fixture
def extractor():
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    retriever = Retriever(store)
    return SkillExtractor(retriever, embedder), store, embedder


async def _seed_engrams(store, embedder, member_id, tenant_id):
    mgr = MemoryManager(store, embedder)
    await mgr.ensure_collections(vector_size=16)

    # Seed 3 similar successful engrams
    for i in range(3):
        run_data = {
            "session_id": f"sess-{i}",
            "user_intent": "lập phiếu chi",
            "tools_called": [
                {"name": "create_payment", "args": {"amount": 100000 + i}, "success": True},
                {"name": "notify_user", "args": {"channel": "telegram"}, "success": True},
            ],
            "final_response": "done",
            "success": True,
        }
        await mgr.ingest(run_data, member_id=member_id, tenant_id=tenant_id)

    # Seed 1 different successful engram
    run_data = {
        "session_id": "sess-diff",
        "user_intent": "xem báo cáo",
        "tools_called": [
            {"name": "get_report", "args": {"month": 6}, "success": True},
        ],
        "final_response": "report",
        "success": True,
    }
    await mgr.ingest(run_data, member_id=member_id, tenant_id=tenant_id)


@pytest.mark.asyncio
async def test_extract_skills_clusters(extractor):
    ext, store, embedder = extractor
    await _seed_engrams(store, embedder, "m1", "t1")

    skills = await ext.extract_skills("m1", "t1", k=10)

    # Should extract at least one skill (payment workflow cluster has 3 engrams)
    assert len(skills) >= 1
    names = [s.name for s in skills]
    assert any("create_payment" in n for n in names)


@pytest.mark.asyncio
async def test_extract_skills_deduplication(extractor):
    ext, store, embedder = extractor
    await _seed_engrams(store, embedder, "m1", "t1")

    # Run extraction twice
    skills1 = await ext.extract_skills("m1", "t1", k=10)
    skills2 = await ext.extract_skills("m1", "t1", k=10)

    # Second run should deduplicate and return empty (or fewer)
    assert len(skills2) <= len(skills1)


@pytest.mark.asyncio
async def test_extract_skills_no_data(extractor):
    ext, store, embedder = extractor
    await MemoryManager(store, embedder).ensure_collections(vector_size=16)

    skills = await ext.extract_skills("m1", "t1", k=10)
    assert skills == []


@pytest.mark.asyncio
async def test_extract_skills_confidence(extractor):
    ext, store, embedder = extractor
    await _seed_engrams(store, embedder, "m1", "t1")

    skills = await ext.extract_skills("m1", "t1", k=10)
    for skill in skills:
        assert 0.0 <= skill.confidence <= 1.0


def test_cosine_sim_identical():
    a = [1.0, 0.0, 0.0]
    b = [1.0, 0.0, 0.0]
    assert SkillExtractor._cosine_sim(a, b) == pytest.approx(1.0)


def test_cluster_engrams_noise():
    ext = SkillExtractor(None, None)  # type: ignore
    docs = [
        {"embedding": [1.0, 0.0, 0.0] + [0.0] * 13},
    ]
    clusters = ext._cluster_engrams(docs)
    assert clusters == []
