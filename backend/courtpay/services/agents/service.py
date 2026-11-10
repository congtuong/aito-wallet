import uuid
from typing import List, Optional
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.agents import AgentSession
from courtpay.schemas.agents import AgentSessionCreate, AgentSessionUpdate
from courtpay.shared.repository import SQLAlchemyRepository


class AgentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = SQLAlchemyRepository(AgentSession, db)

    async def list_sessions(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID, limit: int = 20
    ) -> List[AgentSession]:
        """List past chat sessions for a member."""
        stmt = (
            select(AgentSession)
            .where(
                AgentSession.tenant_id == tenant_id,
                AgentSession.member_id == member_id,
            )
            .order_by(desc(AgentSession.updated_at))
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create_session(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        data: AgentSessionCreate,
    ) -> AgentSession:
        """Create a new chat session."""
        session = AgentSession(
            tenant_id=tenant_id,
            member_id=member_id,
            channel=data.channel,
            name=data.name,
        )
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def get_session(self, session_id: uuid.UUID) -> Optional[AgentSession]:
        """Get a single chat session by ID."""
        return await self.repo.get_by_id(session_id)

    async def update_session(
        self, session_id: uuid.UUID, data: AgentSessionUpdate
    ) -> Optional[AgentSession]:
        """Update session messages or name."""
        session = await self.repo.get_by_id(session_id)
        if not session:
            return None

        if data.messages is not None:
            session._messages = data.messages

        if data.name is not None:
            session.name = data.name

        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def delete_session(self, session_id: uuid.UUID) -> bool:
        """Delete a chat session."""
        return await self.repo.delete(session_id)
