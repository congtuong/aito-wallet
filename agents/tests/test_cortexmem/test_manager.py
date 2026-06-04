"""Tests for MemoryManager (TDD)."""

import pytest

from cortexmem.base import VectorDocument
from cortexmem.manager import MemoryManager
from cortexmem.stores.qdrant import QdrantVectorStore


class FakeEmbedder:
    """Deterministic embedder for tests."""

    async def embed(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0] + [0.0] * 13

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] + [0.0] * 13 for _ in texts]


@pytest.fixture
def manager():
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    return MemoryManager(store, embedder)


@pytest.mark.asyncio
async def test_ingest_and_retrieve(manager):
    mgr = manager
    await mgr.ensure_collections(vector_size=16)
    run_data = {
        "session_id": "s1",
        "user_intent": "lập phiếu chi",
        "tools_called": [{"name": "pay", "args": {}, "success": True}],
        "final_response": "done",
        "success": True,
    }
    await mgr.ingest(run_data, member_id="m1", tenant_id="t1")

    results = await mgr.retrieve("lập phiếu chi", member_id="m1", tenant_id="t1", query_type="semantic")
    assert len(results) >= 1
    assert any("lập phiếu chi" in r["content"] for r in results)


@pytest.mark.asyncio
async def test_ingest_ghost(manager):
    mgr = manager
    await mgr.ensure_collections(vector_size=16)
    await mgr.ingest_ghost(
        session_id="s1",
        member_id="m1",
        tenant_id="t1",
        failure_tool={"name": "pay", "args": {}, "error_hint": "fail"},
        recovery_tools=[{"name": "retry_pay", "args": {}}],
        ghost_type="retry",
    )

    results = await mgr.retrieve("payment failure", member_id="m1", tenant_id="t1", query_type="ghost")
    assert len(results) >= 1
    assert any("Failure:" in r["content"] for r in results)


@pytest.mark.asyncio
async def test_retrieve_wrong_member(manager):
    mgr = manager
    await mgr.ensure_collections(vector_size=16)
    run_data = {
        "session_id": "s1",
        "user_intent": "lập phiếu chi",
        "tools_called": [],
        "success": True,
    }
    await mgr.ingest(run_data, member_id="m1", tenant_id="t1")

    results = await mgr.retrieve("lập phiếu chi", member_id="m2", tenant_id="t1", query_type="semantic")
    assert results == []


@pytest.mark.asyncio
async def test_ensure_collections(manager):
    mgr = manager
    # Should not raise
    await mgr.ensure_collections(vector_size=16)
