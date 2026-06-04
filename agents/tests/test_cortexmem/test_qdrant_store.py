"""Tests for QdrantVectorStore (TDD)."""

import pytest

from cortexmem.stores.qdrant import QdrantVectorStore
from cortexmem.base import VectorDocument


@pytest.fixture
def store():
    return QdrantVectorStore(location=":memory:")


@pytest.mark.asyncio
async def test_ensure_collection_creates_new(store):
    await store.ensure_collection("test_coll", vector_size=3)
    # Should not raise; collection exists internally


@pytest.mark.asyncio
async def test_add_and_search_document(store):
    await store.ensure_collection("test_coll", vector_size=3)

    doc = VectorDocument(
        id="doc-1",
        content="hello world",
        metadata={"member_id": "m1"},
        embedding=[1.0, 0.0, 0.0],
    )
    await store.add_documents([doc], "test_coll")

    results = await store.search(
        query=[1.0, 0.0, 0.0],
        collection="test_coll",
        k=1,
    )
    assert len(results) == 1
    assert results[0].id == "doc-1"
    assert results[0].content == "hello world"


@pytest.mark.asyncio
async def test_search_with_filter(store):
    await store.ensure_collection("test_coll", vector_size=3)

    docs = [
        VectorDocument(id="d1", content="a", metadata={"member_id": "m1"}, embedding=[1.0, 0.0, 0.0]),
        VectorDocument(id="d2", content="b", metadata={"member_id": "m2"}, embedding=[1.0, 0.0, 0.0]),
    ]
    await store.add_documents(docs, "test_coll")

    results = await store.search(
        query=[1.0, 0.0, 0.0],
        collection="test_coll",
        filter={"member_id": "m1"},
        k=10,
    )
    assert len(results) == 1
    assert results[0].id == "d1"


@pytest.mark.asyncio
async def test_search_returns_empty_for_no_match(store):
    await store.ensure_collection("test_coll", vector_size=3)
    results = await store.search([1.0, 0.0, 0.0], "test_coll", k=1)
    assert results == []


@pytest.mark.asyncio
async def test_add_multiple_documents(store):
    await store.ensure_collection("test_coll", vector_size=3)

    docs = [
        VectorDocument(id=f"d{i}", content=f"doc {i}", embedding=[i / 10, 0.0, 0.0])
        for i in range(5)
    ]
    await store.add_documents(docs, "test_coll")

    results = await store.search([0.4, 0.0, 0.0], "test_coll", k=3)
    assert len(results) == 3
    assert results[0].id == "d4"


@pytest.mark.asyncio
async def test_delete_collection(store):
    await store.ensure_collection("to_delete", vector_size=3)
    await store.delete_collection("to_delete")
    # After deletion, searching should return empty
    results = await store.search([1.0, 0.0, 0.0], "to_delete", k=1)
    assert results == []
