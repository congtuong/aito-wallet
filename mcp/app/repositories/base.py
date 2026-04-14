"""Base repository with CRUD operations."""
import uuid
from typing import Protocol, TypeVar, runtime_checkable
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


@runtime_checkable
class RepositoryProtocol(Protocol[ModelType]):
    """Protocol defining the repository interface."""

    async def get_by_id(self, id: uuid.UUID) -> ModelType | None: ...

    async def get_all(self, **filters) -> list[ModelType]: ...

    async def create(self, **kwargs) -> ModelType: ...

    async def update(self, id: uuid.UUID, **kwargs) -> ModelType | None: ...

    async def delete(self, id: uuid.UUID) -> bool: ...


class SQLAlchemyRepository:
    """SQLAlchemy implementation of repository pattern."""

    def __init__(self, model: type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, id: uuid.UUID) -> ModelType | None:
        result = await self.session.get(self.model, id)
        return result

    async def get_all(self, **filters) -> list[ModelType]:
        stmt = select(self.model)
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create(self, **kwargs) -> ModelType:
        instance = self.model(**kwargs)
        self.session.add(instance)
        await self.session.flush()
        return instance

    async def update(self, id: uuid.UUID, **kwargs) -> ModelType | None:
        instance = await self.get_by_id(id)
        if instance is None:
            return None
        for key, value in kwargs.items():
            setattr(instance, key, value)
        await self.session.flush()
        return instance

    async def delete(self, id: uuid.UUID) -> bool:
        instance = await self.get_by_id(id)
        if instance is None:
            return False
        await self.session.delete(instance)
        await self.session.flush()
        return True
