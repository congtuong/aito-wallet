"""OpenAI embedder implementation for CortexMem."""

from openai import AsyncOpenAI

from cortexmem.base import Embedder


class OpenAIEmbedder(Embedder):
    """OpenAI text embedding via API."""

    def __init__(
        self, api_key: str | None = None, model: str = "text-embedding-3-small", *, client: AsyncOpenAI | None = None
    ) -> None:
        if client is not None:
            self._client = client
        elif api_key is not None:
            self._client = AsyncOpenAI(api_key=api_key)
        else:
            raise ValueError("Either api_key or client must be provided")
        self._model = model

    async def embed(self, text: str) -> list[float]:
        """Embed a single text."""
        response = await self._client.embeddings.create(
            input=text,
            model=self._model,
        )
        return response.data[0].embedding

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts."""
        if not texts:
            return []

        response = await self._client.embeddings.create(
            input=texts,
            model=self._model,
        )
        return [item.embedding for item in response.data]
