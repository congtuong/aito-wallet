"""LiteLLM provider catalog and per-user BYOK configuration API."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.llm.catalog import ProviderCatalogImpl
from courtpay_agents.agent.llm.container import build_llm_config_service
from courtpay_agents.agent.llm.domain import LLMConfigError
from courtpay_agents.auth import get_current_user
from courtpay_agents.database import get_db

router = APIRouter(prefix="/llm", tags=["llm-config"])


class SaveConfigRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=80)
    fields: dict[str, str] = Field(default_factory=dict)


class ModelListResponse(BaseModel):
    models: list[str]


def _service(db: AsyncSession):
    from courtpay_agents.agent.agui_factory import invalidate_user_agent_cache

    return build_llm_config_service(
        db, on_change=lambda user_id: invalidate_user_agent_cache(user_id)
    )


def _error(exc: LLMConfigError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"code": exc.code, "message": str(exc), "fields": exc.fields},
    )


@router.get("/providers")
async def list_providers(user: Annotated[dict, Depends(get_current_user)]):
    """Return the chat-capable provider catalog and dynamic field contracts."""
    return [
        spec.public_dict()
        for spec in ProviderCatalogImpl().list_providers()
    ]


@router.get("/providers/{provider}/models", response_model=ModelListResponse)
async def list_models(
    provider: str,
    user: Annotated[dict, Depends(get_current_user)],
    q: str = "",
):
    try:
        return {"models": ProviderCatalogImpl().models(provider, q)}
    except LLMConfigError as exc:
        raise _error(exc) from exc


@router.get("/config")
async def get_config(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[dict, Depends(get_current_user)],
):
    return await _service(db).get(uuid.UUID(str(user["user_id"])))


@router.put("/config")
async def save_config(
    body: SaveConfigRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[dict, Depends(get_current_user)],
):
    try:
        return await _service(db).save(
            uuid.UUID(str(user["user_id"])), body.provider, body.fields
        )
    except LLMConfigError as exc:
        raise _error(exc) from exc


@router.delete("/config", status_code=status.HTTP_204_NO_CONTENT)
async def delete_config(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[dict, Depends(get_current_user)],
):
    await _service(db).delete(uuid.UUID(str(user["user_id"])))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
