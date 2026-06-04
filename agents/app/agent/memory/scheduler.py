"""APScheduler-based cron for CortexMem DreamPhase and self-evolution."""

import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.agent.memory.members import get_active_member_tenants
from app.agent.memory.setup import get_memory_manager
from app.database import async_session_maker
from app.config import settings

MAX_DREAM_CONCURRENCY = 5

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _run_evolution(tenant_ids: set[str]):
    """Self-evolution pass: analyze traces and propose mutations."""
    from app.agent.evolution.engine import EvolutionEngine

    logger.info("Evolution starting for %s tenants", len(tenant_ids))
    engine = EvolutionEngine()

    async with async_session_maker() as session:
        for tenant_id in tenant_ids:
            try:
                report = await engine.evolve(session, tenant_id, since_days=7)
                logger.info(
                    "Evolution for %s: %s mutations proposed, %s recurring failures",
                    tenant_id,
                    report["mutations_created"],
                    report["recurring_failures"],
                )
            except Exception as exc:
                logger.exception("Evolution failed for %s: %s", tenant_id, exc)


async def _run_dream_phase():
    """Nightly consolidation job."""
    logger.info("DreamPhase cron starting at %s", datetime.utcnow().isoformat())
    memory_manager = get_memory_manager()
    if memory_manager is None:
        logger.warning("Memory manager not available, skipping DreamPhase")
        return

    try:
        from cortexmem.dream import DreamPhase
        from cortexmem.skill_extractor import SkillExtractor
        from cortexmem.retriever import Retriever

        retriever = Retriever(memory_manager._store)
        extractor = SkillExtractor(retriever, memory_manager._embedder)
        dream = DreamPhase(memory_manager, extractor)

        async with async_session_maker() as session:
            members = await get_active_member_tenants(session, since_days=30)

        if not members:
            logger.info("No active members found for DreamPhase")
            return

        total_replayed = 0
        total_decayed = 0
        total_skills = 0
        tenant_ids: set[str] = set()

        semaphore = asyncio.Semaphore(MAX_DREAM_CONCURRENCY)

        async def _run_one(member_id: str, tenant_id: str) -> tuple[int, int, int, int]:
            async with semaphore:
                try:
                    report = await dream.dream(member_id=member_id, tenant_id=tenant_id)
                    logger.info(
                        "DreamPhase for %s/%s: replayed=%s pruned=%s skills=%s",
                        tenant_id,
                        member_id,
                        report.engrams_replayed,
                        report.memories_pruned,
                        report.skills_extracted,
                    )
                    return (
                        report.engrams_replayed,
                        report.memories_decayed,
                        report.memories_pruned,
                        report.skills_extracted,
                    )
                except Exception as exc:
                    logger.exception("DreamPhase failed for %s/%s: %s", tenant_id, member_id, exc)
                    return 0, 0, 0, 0

        results = await asyncio.gather(*[
            _run_one(member_id, tenant_id) for member_id, tenant_id in members
        ])

        for replayed, decayed, pruned, skills in results:
            total_replayed += replayed
            total_decayed += decayed
            total_skills += skills

        for _, tenant_id in members:
            tenant_ids.add(tenant_id)

        logger.info(
            "DreamPhase complete total: replayed=%s decayed=%s pruned=%s skills=%s members=%s",
            total_replayed,
            total_decayed,
            sum(r[2] for r in results),
            total_skills,
            len(members),
        )

        # Run self-evolution after DreamPhase
        await _run_evolution(tenant_ids)
    except Exception as exc:
        logger.exception("DreamPhase failed: %s", exc)


def start_scheduler() -> AsyncIOScheduler:
    """Start and return the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = AsyncIOScheduler()
    # Run at 3:07 AM daily (offset from :00 to avoid fleet thundering herd)
    _scheduler.add_job(
        _run_dream_phase,
        trigger=CronTrigger(hour=3, minute=7),
        id="cortexmem_dream_phase",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("CortexMem scheduler started")
    return _scheduler


def shutdown_scheduler() -> None:
    """Stop the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("CortexMem scheduler stopped")
