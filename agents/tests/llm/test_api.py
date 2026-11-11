import uuid

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from courtpay_agents.auth import get_current_user
from courtpay_agents.database import get_db
from courtpay_agents.routers import llm_config


@pytest.mark.asyncio
async def test_provider_catalog_and_config_crud(db_session, user_id):
    app = FastAPI()
    app.include_router(llm_config.router, prefix="/api")

    async def override_db():
        yield db_session

    async def override_user():
        return {"user_id": str(user_id)}

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        providers = await client.get("/api/llm/providers")
        assert providers.status_code == 200
        ids = {item["id"] for item in providers.json()}
        assert {"openai", "azure", "bedrock", "ollama", "custom_openai"} <= ids

        models = await client.get("/api/llm/providers/openai/models?q=gpt-4o")
        assert models.status_code == 200
        assert models.json()["models"]

        config = await client.get("/api/llm/config")
        assert config.json()["configured"] is False

        saved = await client.put(
            "/api/llm/config",
            json={
                "provider": "openai",
                "fields": {"model": "gpt-4o", "api_key": "sk-test"},
            },
        )
        assert saved.status_code == 200
        assert saved.json()["fields"]["api_key"] == "••••••••"

        fetched = await client.get("/api/llm/config")
        assert fetched.json()["provider"] == "openai"
        assert "sk-test" not in fetched.text

        deleted = await client.delete("/api/llm/config")
        assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_invalid_fields_return_422(db_session, user_id):
    app = FastAPI()
    app.include_router(llm_config.router, prefix="/api")

    async def override_db():
        yield db_session

    async def override_user():
        return {"user_id": str(user_id)}

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/llm/config",
            json={"provider": "openai", "fields": {"model": "gpt-4o"}},
        )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_llm_fields"
