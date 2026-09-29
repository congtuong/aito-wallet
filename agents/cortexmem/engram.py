"""Engram builder for CortexMem — per-run memory unit."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

from cortexmem.base import DecayProfile


class ProceduralUnit(BaseModel):
    """Tool fingerprint and behavior vector."""

    tool_sequence: list[tuple[str, str]]
    behavior_vector: list[float]
    outcome: str


class SemanticUnit(BaseModel):
    """Preference signals and style descriptors."""

    preference_signals: list[str]
    communication_style: list[str]
    common_patterns: list[str]


class EpisodicUnit(BaseModel):
    """Conversation segment snapshot."""

    user_intent: str
    tools_called: list[dict[str, Any]]
    final_response: str
    success: bool


class Engram(BaseModel):
    """Multi-faceted memory unit from a single agent run."""

    session_id: str
    member_id: str
    tenant_id: str
    created_at: datetime
    procedural: ProceduralUnit
    semantic: SemanticUnit
    episodic: EpisodicUnit
    decay_profile: DecayProfile = DecayProfile.EPISODIC


class EngramBuilder:
    """Build Engram from agent run output / reflection record."""

    @staticmethod
    def _hash_args(args: dict[str, Any]) -> str:
        """Deterministic hash of tool arguments."""
        canonical = json.dumps(args, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(canonical.encode()).hexdigest()[:16]

    @staticmethod
    def _build_behavior_vector(tool_sequence: list[tuple[str, str]]) -> list[float]:
        """Create a simple dense fingerprint from tool sequence."""
        if not tool_sequence:
            return []
        # Deterministic float vector from hashed sequence
        sequence_str = json.dumps(tool_sequence, sort_keys=True)
        hash_bytes = hashlib.sha256(sequence_str.encode()).digest()
        # Use first 16 bytes as 16-dim float vector normalized [-1, 1]
        vector = [(b / 127.5) - 1.0 for b in hash_bytes[:16]]
        return vector

    @classmethod
    async def build(
        cls,
        run_data: dict[str, Any],
        member_id: str,
        tenant_id: str,
        llm_extract: Any | None = None,
    ) -> Engram:
        """Construct Engram from reflection record or run output."""
        session_id = str(run_data.get("session_id") or run_data.get("run_id") or "")
        user_intent = str(run_data.get("user_intent") or "")
        tools_called = list(run_data.get("tools_called") or [])
        success = bool(run_data.get("success", True))
        final_response = str(run_data.get("final_response") or "")

        tool_sequence = []
        for tool in tools_called:
            name = tool.get("name", "unknown")
            args = tool.get("args", {})
            tool_sequence.append((name, cls._hash_args(args)))

        outcome = "success" if success else "failure"

        procedural = ProceduralUnit(
            tool_sequence=tool_sequence,
            behavior_vector=cls._build_behavior_vector(tool_sequence),
            outcome=outcome,
        )

        if llm_extract is not None:
            semantic = await llm_extract(user_intent, tools_called, final_response)
        else:
            semantic = SemanticUnit(
                preference_signals=[],
                communication_style=[],
                common_patterns=[],
            )

        episodic = EpisodicUnit(
            user_intent=user_intent,
            tools_called=tools_called,
            final_response=final_response,
            success=success,
        )

        return Engram(
            session_id=session_id,
            member_id=member_id,
            tenant_id=tenant_id,
            created_at=datetime.now(timezone.utc),
            procedural=procedural,
            semantic=semantic,
            episodic=episodic,
            decay_profile=DecayProfile.EPISODIC,
        )

    @classmethod
    def to_documents(cls, engram: Engram) -> list[dict[str, Any]]:
        """Convert Engram to vector-store-ready document dicts.

        Returns one doc per channel (procedural, semantic, episodic).
        """
        docs = []
        base_meta = {
            "session_id": engram.session_id,
            "member_id": engram.member_id,
            "tenant_id": engram.tenant_id,
            "created_at": engram.created_at.isoformat(),
        }

        # Procedural document
        proc_content = json.dumps(
            {
                "tool_sequence": engram.procedural.tool_sequence,
                "outcome": engram.procedural.outcome,
            },
            sort_keys=True,
        )
        docs.append(
            {
                "id": f"{engram.session_id}_proc",
                "content": proc_content,
                "metadata": {**base_meta, "channel": "procedural", "decay_profile": engram.decay_profile.value},
                "embedding": engram.procedural.behavior_vector,
            }
        )

        # Semantic document (content = user intent for now)
        docs.append(
            {
                "id": f"{engram.session_id}_sem",
                "content": engram.episodic.user_intent,
                "metadata": {**base_meta, "channel": "semantic", "decay_profile": DecayProfile.SEMANTIC.value},
                "embedding": [],  # Will be filled by embedder
            }
        )

        # Episodic document
        episodic_content = json.dumps(
            {
                "user_intent": engram.episodic.user_intent,
                "tools_called": [t["name"] for t in engram.episodic.tools_called],
                "success": engram.episodic.success,
            },
            sort_keys=True,
        )
        docs.append(
            {
                "id": f"{engram.session_id}_epi",
                "content": episodic_content,
                "metadata": {**base_meta, "channel": "episodic", "decay_profile": engram.decay_profile.value},
                "embedding": [],  # Will be filled by embedder
            }
        )

        return docs
