"""APScheduler-based cron for CortexMem DreamPhase and self-evolution.

Jobs:
  - 3:07 AM daily:    DreamPhase (vector memory consolidation)
  - 3:37 AM Sunday:   UserSkillProfile consolidation (LLM-driven dedup/prune)
  - 3:47 AM Sunday:   UserSkillProfile decay (per-note half-life)
"""

import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.agent.memory.members import get_active_member_tenants, get_active_user_ids
from app.agent.memory.setup import get_memory_manager, get_llm_extractor, get_profile_store
from app.database import async_session_maker
from app.config import settings

MAX_DREAM_CONCURRENCY = 5
MAX_PROFILE_CONCURRENCY = 8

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


# ---- UserSkillProfile cron jobs (A-Mem maintenance) ----


async def _run_profile_consolidation():
    """Weekly LLM-driven consolidation of UserSkillProfile notes."""
    logger.info("Profile consolidation cron starting at %s", datetime.utcnow().isoformat())
    store = get_profile_store()
    if store is None:
        logger.info("Profile store unavailable, skipping consolidation")
        return
    llm_extractor = get_llm_extractor()

    try:
        async with async_session_maker() as session:
            user_ids = await get_active_user_ids(session, since_days=30)
        if not user_ids:
            logger.info("No active user profiles for consolidation")
            return

        from cortexmem.note_evolution import consolidate_profile_via_llm, cluster_trajectories

        semaphore = asyncio.Semaphore(MAX_PROFILE_CONCURRENCY)

        async def _run_one(uid: str) -> tuple[int, int]:
            async with semaphore:
                try:
                    profile = await store.get(uid)
                    trajectories_merged = cluster_trajectories(profile)
                    consolidated = await consolidate_profile_via_llm(
                        profile, llm_extractor=llm_extractor, store=store, user_id=uid,
                    )
                    return (trajectories_merged, len(consolidated.notes))
                except Exception as exc:
                    logger.exception("Consolidation failed for %s: %s", uid, exc)
                    return (0, 0)

        results = await asyncio.gather(*[_run_one(uid) for uid in user_ids])
        total_trajectories = sum(r[0] for r in results)
        total_notes = sum(r[1] for r in results)
        logger.info(
            "Profile consolidation complete: users=%s trajectory_merges=%s notes=%s",
            len(user_ids), total_trajectories, total_notes,
        )
    except Exception as exc:
        logger.exception("Profile consolidation failed: %s", exc)


async def _run_profile_decay():
    """Weekly per-note half-life decay on active UserSkillProfile notes."""
    logger.info("Profile decay cron starting at %s", datetime.utcnow().isoformat())
    store = get_profile_store()
    if store is None:
        logger.info("Profile store unavailable, skipping decay")
        return

    try:
        async with async_session_maker() as session:
            user_ids = await get_active_user_ids(session, since_days=30)
        if not user_ids:
            logger.info("No active user profiles for decay")
            return

        semaphore = asyncio.Semaphore(MAX_PROFILE_CONCURRENCY)

        async def _run_one(uid: str) -> bool:
            async with semaphore:
                try:
                    await store.apply_decay(uid)
                    return True
                except Exception as exc:
                    logger.exception("Decay failed for %s: %s", uid, exc)
                    return False

        results = await asyncio.gather(*[_run_one(uid) for uid in user_ids])
        logger.info(
            "Profile decay complete: users=%s ok=%s",
            len(user_ids), sum(1 for r in results if r),
        )
    except Exception as exc:
        logger.exception("Profile decay failed: %s", exc)


def start_scheduler() -> AsyncIOScheduler:
    """Start and return the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = AsyncIOScheduler()
    # DreamPhase (vector memory): 3:07 AM daily
    _scheduler.add_job(
        _run_dream_phase,
        trigger=CronTrigger(hour=3, minute=7),
        id="cortexmem_dream_phase",
        replace_existing=True,
    )
    # Profile consolidation: 3:37 AM Sunday (LLM-driven dedup/prune/rewrite)
    _scheduler.add_job(
        _run_profile_consolidation,
        trigger=CronTrigger(day_of_week="sun", hour=3, minute=37),
        id="profile_consolidation",
        replace_existing=True,
    )
    # Profile decay: 3:47 AM Sunday (per-note half-life)
    _scheduler.add_job(
        _run_profile_decay,
        trigger=CronTrigger(day_of_week="sun", hour=3, minute=47),
        id="profile_decay",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("CortexMem scheduler started (3 jobs: dream, consolidate, decay)")
    return _scheduler


def shutdown_scheduler() -> None:
    """Stop the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("CortexMem scheduler stopped")
