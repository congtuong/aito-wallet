"""Tests for QueryRouter and Retriever (TDD)."""

import pytest

from cortexmem.retriever import QueryRouter, Retriever
from cortexmem.base import DecayProfile


def test_query_router_semantic():
    cols = QueryRouter.route("semantic")
    assert cols == ["cortex_semantic"]


def test_query_router_default():
    cols = QueryRouter.route(None)
    assert "cortex_semantic" in cols
    assert "cortex_episodic" in cols
    assert "cortex_procedural" in cols


def test_query_router_unknown():
    cols = QueryRouter.route("unknown")
    assert "cortex_semantic" in cols


def test_cosine_sim_identical():
    v = [1.0, 2.0, 3.0]
    assert Retriever._cosine_sim(v, v) == pytest.approx(1.0)


def test_cosine_sim_orthogonal():
    a = [1.0, 0.0]
    b = [0.0, 1.0]
    assert Retriever._cosine_sim(a, b) == pytest.approx(0.0)


def test_cosine_sim_empty():
    assert Retriever._cosine_sim([], [1.0]) == 0.0


def test_decay_rerank():
    from datetime import datetime, timezone, timedelta
    docs = [
        {
            "metadata": {
                "decay_profile": DecayProfile.EPISODIC.value,
                "created_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
            },
            "score": 1.0,
        },
        {
            "metadata": {
                "decay_profile": DecayProfile.EPISODIC.value,
                "created_at": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
            },
            "score": 1.0,
        },
    ]
    result = Retriever._apply_decay_rerank(docs)
    assert result[0]["score"] > result[1]["score"]


def test_mmr_select():
    query = [1.0, 0.0]
    docs = [
        {"embedding": [1.0, 0.0], "score": 1.0},
        {"embedding": [0.9, 0.1], "score": 0.9},
        {"embedding": [0.0, 1.0], "score": 0.5},
    ]
    selected = Retriever._mmr_select(docs, query, k=2, lambda_param=0.75)
    assert len(selected) == 2
    # Should pick diverse second doc
    assert selected[0]["embedding"] == [1.0, 0.0]


@pytest.mark.asyncio
async def test_retrieve_integration():
    from cortexmem.stores.qdrant import QdrantVectorStore
    from cortexmem.base import VectorDocument

    store = QdrantVectorStore(location=":memory:")
    retriever = Retriever(store)

    await store.ensure_collection("cortex_semantic", vector_size=3)
    doc = VectorDocument(
        id="d1",
        content="test",
        metadata={"member_id": "m1", "tenant_id": "t1", "decay_profile": DecayProfile.SEMANTIC.value, "created_at": "2026-01-01T00:00:00+00:00"},
        embedding=[1.0, 0.0, 0.0],
    )
    await store.add_documents([doc], "cortex_semantic")

    results = await retriever.retrieve(
        query_embedding=[1.0, 0.0, 0.0],
        member_id="m1",
        tenant_id="t1",
        query_type="semantic",
        k=1,
    )
    assert len(results) == 1
    assert results[0]["id"] == "d1"


def test_ghost_boost():
    docs = [{"score": 0.5, "metadata": {}}]
    # Ghost boost applied inside retrieve when query_type == ghost
    # We test the constant
    assert Retriever.GHOST_BOOST == 0.2
