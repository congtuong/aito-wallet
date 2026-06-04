"""Execution trace logging for self-evolution."""

import time
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evolution import ExecutionTrace


class TraceLogger:
    """Log agent runs for later evolution analysis."""

    async def log(
        self,
        session: AsyncSession,
        *,
        tenant_id: str | uuid.UUID,
        member_id: str | uuid.UUID,
        session_id: str,
        user_intent: str | None = None,
        tools_called: list[dict[str, Any]] | None = None,
        final_response: str | None = None,
        success: bool | None = None,
        token_count: int | None = None,
        latency_ms: int | None = None,
        reflection: dict[str, Any] | None = None,
    ) -> None:
        """Persist an execution trace."""
        trace = ExecutionTrace(
            tenant_id=tenant_id,
            member_id=member_id,
            session_id=session_id,
            user_intent=user_intent,
            tools_called=tools_called,
            final_response=final_response,
            success=success,
            token_count=token_count,
            latency_ms=latency_ms,
            reflection=reflection,
        )
        session.add(trace)
        await session.commit()

    @staticmethod
    def extract_tools_from_reflection(reflection: dict[str, Any] | None) -> list[dict[str, Any]]:
        """Normalize tools_called from reflection record."""
        if not reflection:
            return []
        tools = reflection.get("tools_called")
        if isinstance(tools, list):
            return tools
        return []
