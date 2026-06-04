"""Tests for OpenAIEmbedder (TDD)."""

from unittest.mock import AsyncMock

import pytest

from cortexmem.embedders.openai import OpenAIEmbedder


@pytest.fixture
def embedder():
    mock_client = AsyncMock()
    return OpenAIEmbedder(client=mock_client, model="text-embedding-3-small")


@pytest.mark.asyncio
async def test_embed_single_text(embedder):
    mock_response = AsyncMock()
    mock_response.data = [AsyncMock(embedding=[0.1, 0.2, 0.3])]
    embedder._client.embeddings.create = AsyncMock(return_value=mock_response)

    result = await embedder.embed("hello world")
    assert result == [0.1, 0.2, 0.3]
    embedder._client.embeddings.create.assert_awaited_once_with(
        input="hello world",
        model="text-embedding-3-small",
    )


@pytest.mark.asyncio
async def test_embed_batch(embedder):
    mock_response = AsyncMock()
    mock_response.data = [
        AsyncMock(embedding=[0.1, 0.2]),
        AsyncMock(embedding=[0.3, 0.4]),
    ]
    embedder._client.embeddings.create = AsyncMock(return_value=mock_response)

    results = await embedder.embed_batch(["hello", "world"])
    assert len(results) == 2
    assert results[0] == [0.1, 0.2]
    assert results[1] == [0.3, 0.4]


@pytest.mark.asyncio
async def test_embed_empty_string(embedder):
    mock_response = AsyncMock()
    mock_response.data = [AsyncMock(embedding=[0.0, 0.0])]
    embedder._client.embeddings.create = AsyncMock(return_value=mock_response)

    result = await embedder.embed("")
    assert result == [0.0, 0.0]


@pytest.mark.asyncio
async def test_embed_batch_empty_list(embedder):
    results = await embedder.embed_batch([])
    assert results == []


def test_missing_key_and_client():
    with pytest.raises(ValueError, match="api_key or client"):
        OpenAIEmbedder()
