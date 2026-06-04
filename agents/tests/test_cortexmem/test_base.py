"""Tests for CortexMem core abstractions (TDD - RED phase)."""

from unittest.mock import AsyncMock

import pytest

from cortexmem.base import VectorDocument, VectorStore, Embedder, DecayProfile


# --- DecayProfile ---

def test_decay_profile_values():
    assert DecayProfile.EPISODIC == "episodic"
    assert DecayProfile.SEMANTIC == "semantic"
    assert DecayProfile.PROCEDURAL == "procedural"
    assert DecayProfile.PERMANENT == "permanent"
    assert DecayProfile.GHOST == "ghost"


# --- VectorDocument ---

def test_vector_document_creation():
    doc = VectorDocument(
        id="doc-1",
        content="test content",
        metadata={"key": "value"},
        embedding=[0.1, 0.2, 0.3],
    )
    assert doc.id == "doc-1"
    assert doc.content == "test content"
    assert doc.metadata == {"key": "value"}
    assert doc.embedding == [0.1, 0.2, 0.3]


# --- VectorStore ABC ---

@pytest.mark.asyncio
async def test_vector_store_add_documents():
    class DummyStore(VectorStore):
        async def add_documents(self, docs, collection):
            self.last_docs = docs
            self.last_collection = collection

        async def search(self, query, collection, filter=None, k=3):
            return []

        async def ensure_collection(self, collection, vector_size):
            pass

        async def delete_collection(self, collection):
            pass

        async def delete_by_id(self, collection, doc_id):
            pass

    store = DummyStore()
    docs = [VectorDocument(id="d1", content="hello", embedding=[0.1, 0.2])]
    await store.add_documents(docs, "test_coll")
    assert store.last_collection == "test_coll"
    assert len(store.last_docs) == 1


@pytest.mark.asyncio
async def test_vector_store_search():
    class DummyStore(VectorStore):
        async def add_documents(self, docs, collection):
            pass

        async def search(self, query, collection, filter=None, k=3):
            return [VectorDocument(id="r1", content="result", embedding=query)]

        async def ensure_collection(self, collection, vector_size):
            pass

        async def delete_collection(self, collection):
            pass

        async def delete_by_id(self, collection, doc_id):
            pass

    store = DummyStore()
    results = await store.search([0.1, 0.2], "test_coll", filter={"member_id": "m1"}, k=5)
    assert len(results) == 1
    assert results[0].id == "r1"


# --- Embedder ABC ---

@pytest.mark.asyncio
async def test_embedder_embed():
    class DummyEmbedder(Embedder):
        async def embed(self, text):
            return [0.1, 0.2, 0.3]

        async def embed_batch(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

    emb = DummyEmbedder()
    result = await emb.embed("hello")
    assert result == [0.1, 0.2, 0.3]


@pytest.mark.asyncio
async def test_embedder_embed_batch():
    class DummyEmbedder(Embedder):
        async def embed(self, text):
            return [0.1, 0.2]

        async def embed_batch(self, texts):
            return [[0.1, 0.2] for _ in texts]

    emb = DummyEmbedder()
    results = await emb.embed_batch(["a", "b", "c"])
    assert len(results) == 3
    assert all(r == [0.1, 0.2] for r in results)
