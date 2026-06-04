"""DreamPhase — nightly consolidation for CortexMem."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from cortexmem.manager import MemoryManager
from cortexmem.skill_extractor import SkillExtractor


@dataclass
class DreamReport:
    """Summary of nightly consolidation."""

    member_id: str
    tenant_id: str
    engrams_replayed: int
    memories_decayed: int
    memories_pruned: int
    skills_extracted: int
    timestamp: datetime


class DreamPhase:
    """Human-sleep-inspired batch consolidation."""

    def __init__(self, memory_manager: MemoryManager, skill_extractor: SkillExtractor) -> None:
        self._manager = memory_manager
        self._skill_extractor = skill_extractor

    async def dream(self, member_id: str, tenant_id: str) -> DreamReport:
        """Run nightly consolidation."""
        now = datetime.now(timezone.utc)

        # 1. Replay: retrieve recent engrams across channels
        engrams_replayed = 0
        for channel in ("semantic", "episodic", "procedural"):
            results = await self._manager.retrieve(
                query="replay", member_id=member_id, tenant_id=tenant_id, query_type=channel, k=100
            )
            engrams_replayed += len(results)

        # 2. Prune decayed memories
        memories_pruned = await self._manager.prune(member_id, tenant_id, threshold=0.1)

        # 3. Skill extraction on past week
        skills = await self._skill_extractor.extract_skills(
            member_id=member_id, tenant_id=tenant_id, k=50
        )

        return DreamReport(
            member_id=member_id,
            tenant_id=tenant_id,
            engrams_replayed=engrams_replayed,
            memories_decayed=memories_pruned,
            memories_pruned=memories_pruned,
            skills_extracted=len(skills),
            timestamp=now,
        )
