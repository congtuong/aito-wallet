"""Probe which Azure deployment can serve embeddings.

The memory layer needs an embedder. This deployment account only
exposes one chat deployment today; the probe checks the usual
embedding deployment names against the configured endpoint so the
memory work can be wired to whatever actually answers.

Run inside the agents container:

    docker compose exec agents uv run python scripts/probe_azure_embeddings.py
"""

import asyncio
import json

import httpx

from app.config import settings

CANDIDATES = [
    settings.AZURE_OPENAI_DEPLOYMENT,
    "text-embedding-3-small",
    "text-embedding-3-large",
    "text-embedding-ada-002",
    "embedding",
    "emb",
]

API_VERSIONS = [
    settings.AZURE_OPENAI_API_VERSION or "2024-12-01-preview",
    "2024-02-01",
]


async def probe(client: httpx.AsyncClient, endpoint: str, key: str, deployment: str, version: str):
    url = f"{endpoint.rstrip('/')}/openai/deployments/{deployment}/embeddings"
    response = await client.post(
        url,
        params={"api-version": version},
        headers={"api-key": key},
        json={"input": "xin chào"},
        timeout=30.0,
    )
    return response


async def main() -> None:
    endpoint = settings.AZURE_OPENAI_ENDPOINT
    key = settings.AZURE_OPENAI_API_KEY
    if not endpoint or not key:
        print("AZURE_OPENAI_ENDPOINT / AZURE_OPENAI_API_KEY not configured")
        return

    async with httpx.AsyncClient() as client:
        for deployment in [d for d in CANDIDATES if d]:
            for version in API_VERSIONS:
                response = await probe(client, endpoint, key, deployment, version)
                status = response.status_code
                detail = ""
                if status == 200:
                    body = response.json()
                    detail = f"dimensions={len(body['data'][0]['embedding'])}"
                else:
                    try:
                        detail = json.dumps(response.json())[:160]
                    except Exception:  # noqa: BLE001
                        detail = response.text[:160]
                print(f"{deployment:28s} api-version={version:24s} -> {status} {detail}")
                if status == 200:
                    print(f"\nWORKING EMBEDDING DEPLOYMENT: {deployment}")
                    return


if __name__ == "__main__":
    asyncio.run(main())
