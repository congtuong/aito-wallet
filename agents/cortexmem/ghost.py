"""GhostMemory — counterfactual memory that learns from failures."""

import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

from cortexmem.base import DecayProfile


class GhostType(str):
    """Ghost classification."""

    RETRY = "retry"
    WORKAROUND = "workaround"
    ESCALATION = "escalation"


class GhostMemory(BaseModel):
    """Failure→recovery pattern for proactive prevention."""

    id: str
    session_id: str
    member_id: str
    tenant_id: str
    failure_context: str
    recovery_path: str
    ghost_type: str
    haunting_score: int = 0
    created_at: datetime
    decay_profile: DecayProfile = DecayProfile.GHOST


class GhostBuilder:
    """Build GhostMemory from failure+recovery pair."""

    @classmethod
    def build(
        cls,
        session_id: str,
        member_id: str,
        tenant_id: str,
        failure_tool: dict[str, Any],
        recovery_tools: list[dict[str, Any]],
        ghost_type: str = GhostType.RETRY,
    ) -> GhostMemory:
        """Construct GhostMemory from failure and successful recovery."""
        failure_context = json.dumps(
            {
                "tool": failure_tool.get("name", "unknown"),
                "args": failure_tool.get("args", {}),
                "error": failure_tool.get("error_hint") or "unknown error",
            },
            sort_keys=True,
            ensure_ascii=True,
        )

        recovery_path = json.dumps(
            [
                {"tool": t.get("name"), "args": t.get("args", {})}
                for t in recovery_tools
            ],
            sort_keys=True,
            ensure_ascii=True,
        )

        return GhostMemory(
            id=f"{session_id}_ghost",
            session_id=session_id,
            member_id=member_id,
            tenant_id=tenant_id,
            failure_context=failure_context,
            recovery_path=recovery_path,
            ghost_type=ghost_type,
            haunting_score=0,
            created_at=datetime.now(timezone.utc),
        )

    @classmethod
    def to_document(cls, ghost: GhostMemory) -> dict[str, Any]:
        """Convert GhostMemory to vector-store-ready document."""
        return {
            "id": ghost.id,
            "content": f"Failure: {ghost.failure_context}\nRecovery: {ghost.recovery_path}",
            "metadata": {
                "session_id": ghost.session_id,
                "member_id": ghost.member_id,
                "tenant_id": ghost.tenant_id,
                "ghost_type": ghost.ghost_type,
                "haunting_score": ghost.haunting_score,
                "created_at": ghost.created_at.isoformat(),
                "channel": "ghost",
                "decay_profile": ghost.decay_profile.value,
            },
            "embedding": [],  # Filled by embedder
        }
