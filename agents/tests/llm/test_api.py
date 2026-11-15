import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from courtpay_agents.auth import get_current_user
from courtpay_agents.database import get_db
from courtpay_agents.envelope import ApiEnvelopeMiddleware, install_error_handlers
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


@pytest.mark.asyncio
async def test_llm_config_rejection_reaches_the_client_envelope(db_session, user_id):
    """A 422 must keep its code, message and per-field errors through /api.

    The envelope handler used to pass the whole ``{code, message, fields}``
    detail through as ``error.fields``. The web client then read
    ``message="Request failed"`` and field errors keyed by ``code``/``message``
    instead of ``api_key``.
    """
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(ApiEnvelopeMiddleware)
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
    assert response.json() == {
        "ok": False,
        "error": {
            "code": "invalid_llm_fields",
            "message": "Some provider fields are invalid.",
            "fields": {"api_key": "This field is required."},
        },
    }


@pytest.mark.asyncio
async def test_private_provider_endpoint_is_rejected_by_the_api(db_session, user_id):
    """Every URL field is guarded, not just api_base.

    ``aws_bedrock_runtime_endpoint`` reaches boto3 as ``endpoint_url``, so a
    private address there is the same SSRF as a private ``api_base``.
    """
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(ApiEnvelopeMiddleware)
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
            json={
                "provider": "bedrock",
                "fields": {
                    "model": "anthropic.claude-3-5-sonnet",
                    "aws_access_key_id": "AK",
                    "aws_secret_access_key": "SK",
                    "aws_bedrock_runtime_endpoint": "https://169.254.169.254",
                },
            },
        )

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "unsafe_provider_url"
        assert (
            "Private or local addresses are not allowed."
            in (error["fields"]["aws_bedrock_runtime_endpoint"])
        )

        # Nothing was persisted.
        config = await client.get("/api/llm/config")
        assert config.json()["data"]["configured"] is False


def _app_for(db_session, user_id):
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(ApiEnvelopeMiddleware)
    app.include_router(llm_config.router, prefix="/api")

    async def override_db():
        yield db_session

    async def override_user():
        return {"user_id": str(user_id)}

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    return app


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "token_uri",
    [
        "https://169.254.169.254/token",
        "HTTPS://169.254.169.254/token",
        "HtTpS://169.254.169.254/token",
        "  https://169.254.169.254/token  ",
        "\thttps://169.254.169.254/token\n",
    ],
)
async def test_vertex_credential_token_uri_ssrf_is_rejected(
    db_session, user_id, monkeypatch, token_uri
):
    """A private token_uri inside the service-account JSON must never reach google-auth."""
    import json
    import socket

    outbound = []

    def _spy(*args, **kwargs):
        outbound.append(args)
        raise AssertionError("outbound connection attempted")

    monkeypatch.setattr(socket, "create_connection", _spy)

    credentials = json.dumps(
        {
            "type": "service_account",
            "project_id": "p",
            "private_key_id": "kid",
            "private_key": "fake-key-material",
            "client_email": "svc@p.iam.gserviceaccount.com",
            "client_id": "123",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": token_uri,
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        }
    )

    app = _app_for(db_session, user_id)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/llm/config",
            json={
                "provider": "vertex_ai",
                "fields": {
                    "model": "gemini-3.8-flash",
                    "vertex_project": "p",
                    "vertex_location": "us-central1",
                    "vertex_credentials": credentials,
                },
            },
        )

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "unsafe_provider_url"
        assert "vertex_credentials" in error["fields"]
        assert outbound == []

        config = await client.get("/api/llm/config")
        assert config.json()["data"]["configured"] is False


@pytest.mark.asyncio
async def test_vertex_credentials_without_token_uri_are_rejected(db_session, user_id):
    import json

    credentials = json.dumps(
        {
            "type": "service_account",
            "project_id": "p",
            "private_key": "fake-key-material",
            "client_email": "svc@p.iam.gserviceaccount.com",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        }
    )

    app = _app_for(db_session, user_id)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/llm/config",
            json={
                "provider": "vertex_ai",
                "fields": {
                    "model": "gemini-3.8-flash",
                    "vertex_project": "p",
                    "vertex_location": "us-central1",
                    "vertex_credentials": credentials,
                },
            },
        )

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "invalid_llm_fields"
        assert error["fields"] == {
            "vertex_credentials": "Credential JSON must include token_uri."
        }


@pytest.mark.asyncio
async def test_bedrock_ambient_aws_credentials_are_not_accepted(
    db_session, user_id, monkeypatch
):
    """Env AWS credentials on the server must not complete a BYOK config."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIAAMBIENT")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "ambient-secret")
    monkeypatch.setenv("AWS_PROFILE", "default")

    app = _app_for(db_session, user_id)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/llm/config",
            json={
                "provider": "bedrock",
                "fields": {
                    "model": "anthropic.claude-3-5-sonnet",
                    "aws_region_name": "us-east-1",
                },
            },
        )

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "invalid_llm_fields"
        assert "aws_access_key_id" in error["fields"]
