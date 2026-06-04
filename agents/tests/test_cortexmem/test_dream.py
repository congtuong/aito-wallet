"""Tests for DreamPhase (TDD)."""

import pytest

from cortexmem.dream import DreamPhase, DreamReport
from cortexmem.manager import MemoryManager
from cortexmem.skill_extractor import SkillExtractor
from cortexmem.stores.qdrant import QdrantVectorStore
from cortexmem.retriever import Retriever


class FakeEmbedder:
    async def embed(self, text: str):
        import hashlib
        h = hashlib.sha256(text.encode()).digest()
        return [(b / 127.5) - 1.0 for b in h[:16]]

    async def embed_batch(self, texts: list[str]):
        return [await self.embed(t) for t in texts]


@pytest.fixture
def dream_phase():
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    mgr = MemoryManager(store, embedder)
    retriever = Retriever(store)
    extractor = SkillExtractor(retriever, embedder)
    return DreamPhase(mgr, extractor), mgr


@pytest.mark.asyncio
async def test_dream_runs_without_error(dream_phase):
    dp, mgr = dream_phase
    await mgr.ensure_collections(vector_size=16)

    report = await dp.dream("m1", "t1")
    assert isinstance(report, DreamReport)
    assert report.member_id == "m1"
    assert report.tenant_id == "t1"


@pytest.mark.asyncio
async def test_dream_counts_engrams(dream_phase):
    dp, mgr = dream_phase
    await mgr.ensure_collections(vector_size=16)

    for i in range(3):
        run_data = {
            "session_id": f"s{i}",
            "user_intent": "test",
            "tools_called": [{"name": "pay", "args": {}, "success": True}],
            "success": True,
        }
        await mgr.ingest(run_data, "m1", "t1")

    report = await dp.dream("m1", "t1")
    assert report.engrams_replayed >= 3
