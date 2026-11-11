"""SQLAlchemy adapter for the active per-user LLM configuration."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.llm.domain import ConfigInput, StoredLLMConfig
from courtpay_agents.models.user_api_key import UserApiKey


class SqlAlchemyConfigStore:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_active(self, user_id: uuid.UUID) -> StoredLLMConfig | None:
        stmt = (
            select(UserApiKey)
            .where(UserApiKey.user_id == user_id)
            .order_by(UserApiKey.created_at.desc(), UserApiKey.id.desc())
            .limit(1)
        )
        row = (await self._db.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return StoredLLMConfig(
            provider=row.provider,
            model=row.model or "",
            encrypted_credentials=row.encrypted_credentials,
            legacy_encrypted_key=row.encrypted_key,
            config=dict(row.config or {}),
            created_at=row.created_at,
        )

    async def save(
        self,
        user_id: uuid.UUID,
        config: ConfigInput,
        encrypted_credentials: str,
    ) -> StoredLLMConfig:
        # One active configuration per user. Replacing it is simpler and
        # deterministic than asking the resolver to guess which saved row wins.
        await self._db.execute(
            delete(UserApiKey).where(UserApiKey.user_id == user_id)
        )
        row = UserApiKey(
            user_id=user_id,
            provider=config.provider,
            model=config.model,
            config=config.config,
            encrypted_credentials=encrypted_credentials,
            encrypted_key=None,
        )
        self._db.add(row)
        await self._db.flush()
        return StoredLLMConfig(
            provider=row.provider,
            model=row.model or "",
            encrypted_credentials=row.encrypted_credentials,
            legacy_encrypted_key=row.encrypted_key,
            config=dict(row.config or {}),
            created_at=row.created_at,
        )

    async def delete(self, user_id: uuid.UUID) -> bool:
        result = await self._db.execute(
            delete(UserApiKey).where(UserApiKey.user_id == user_id)
        )
        await self._db.flush()
        return bool(result.rowcount)
