"""Base repository with CRUD operations."""
import uuid
from typing import TypeVar
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class SQLAlchemyRepository:
    """SQLAlchemy implementation of repository pattern."""

    def __init__(self, model: type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, id: uuid.UUID) -> ModelType | None:
        result = await self.session.get(self.model, id)
        return result

    async def create(self, **kwargs) -> ModelType:
        instance = self.model(**kwargs)
        self.session.add(instance)
        await self.session.flush()
        return instance
