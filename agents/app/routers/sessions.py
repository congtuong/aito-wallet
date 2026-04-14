"""Sessions router for managing agent sessions."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.session import get_sessions_for_member
from app.database import get_db

router = APIRouter(prefix="/chat", tags=["sessions"])


@router.get("/sessions")
async def list_sessions(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all chat sessions for a member.

    Args:
        tenant_id: Tenant ID
        member_id: Member ID
        db: Database session

    Returns:
        List of session summaries
    """
    sessions = await get_sessions_for_member(
        db=db,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )

    return [
        {
            "id": str(s.id),
            "channel": s.channel,
            "message_count": len(s.messages),
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        }
        for s in sessions
    ]
