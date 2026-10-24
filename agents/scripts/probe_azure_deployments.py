"""Probe which chat deployments the Azure account exposes.

The configured deployment (gpt-6-luna) is a reasoning model: every turn
costs seconds. This probe checks the common deployment names so the
latency work can pick from what the account actually has.

Run inside the agents container:

    docker compose exec agents uv run python scripts/probe_azure_deployments.py
"""

import asyncio
import json
import time

import httpx

from courtpay_agents.config import settings

CANDIDATES = [
    settings.AZURE_OPENAI_DEPLOYMENT,
    "gpt-4o-mini",
    "gpt-4.1-mini",
    "gpt-4o",
    "gpt-4.1",
    "gpt-5-mini",
    "gpt-5",
    "o4-mini",
    "gpt-oss-120b",
]

API_VERSIONS = [
    settings.AZURE_OPENAI_API_VERSION or "2024-12-01-preview",
]


async def probe(client: httpx.AsyncClient, deployment: str, version: str):
    url = (
        f"{settings.AZURE_OPENAI_ENDPOINT.rstrip('/')}"
        f"/openai/deployments/{deployment}/chat/completions"
    )
    started = time.perf_counter()
    response = await client.post(
        url,
        params={"api-version": version},
        headers={"api-key": settings.AZURE_OPENAI_API_KEY or ""},
        json={
            "messages": [{"role": "user", "content": "Reply with the single word OK"}],
            "max_tokens": 16,
        },
        timeout=45.0,
    )
    return response, time.perf_counter() - started


def _error_detail(response) -> str:
    """A short description of a non-200 response."""
    try:
        return json.dumps(response.json())[:120]
    except Exception:  # noqa: BLE001
        return response.text[:120]


def _print_success(deployment: str, elapsed: float, body: dict) -> None:
    """Print the line for a deployment that answered with 200."""
    text = body["choices"][0]["message"].get("content", "")
    print(
        f"{deployment:24s} -> OK  {elapsed:.2f}s  "
        f"model={body.get('model')}  reply={text[:40]!r}"
    )


def _print_response(deployment: str, response, elapsed: float) -> None:
    """Print the line for one probe response."""
    if response.status_code == 200:
        _print_success(deployment, elapsed, response.json())
    else:
        print(f"{deployment:24s} -> {response.status_code} {_error_detail(response)}")


async def main() -> None:
    if not settings.AZURE_OPENAI_ENDPOINT or not settings.AZURE_OPENAI_API_KEY:
        print("Azure is not configured")
        return

    async with httpx.AsyncClient() as client:
        for deployment in [d for d in CANDIDATES if d]:
            for version in API_VERSIONS:
                try:
                    response, elapsed = await probe(client, deployment, version)
                except Exception as exc:  # noqa: BLE001
                    print(f"{deployment:24s} -> ERROR {type(exc).__name__}: {exc}")
                    continue
                _print_response(deployment, response, elapsed)


if __name__ == "__main__":
    asyncio.run(main())
