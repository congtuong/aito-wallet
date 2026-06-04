"""Evolution engine — nightly self-improvement orchestrator."""

import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.evolution.analyzer import PatternAnalyzer
from app.agent.evolution.mutator import PromptMutator, SkillMutator
from app.models.evolution import ExecutionTrace, ProposedMutation

logger = logging.getLogger(__name__)


class EvolutionEngine:
    """Orchestrate trace analysis, mutation generation, and Pareto scoring."""

    def __init__(self) -> None:
        self._analyzer = PatternAnalyzer()
        self._prompt_mutator = PromptMutator()
        self._skill_mutator = SkillMutator()

    async def evolve(
        self,
        session: AsyncSession,
        tenant_id: str,
        since_days: int = 7,
    ) -> dict[str, Any]:
        """Run one evolution cycle for a tenant.

        Returns report dict with mutations_created, recurring_failures, etc.
        """
        logger.info("Evolution starting for tenant %s", tenant_id)

        analysis = await self._analyzer.analyze(session, tenant_id, since_days=since_days)

        prompt_mutations = self._prompt_mutator.propose(tenant_id, analysis)
        skill_mutations = self._skill_mutator.propose(tenant_id, analysis)
        all_mutations = prompt_mutations + skill_mutations

        # Score mutations with Pareto multi-objective
        scored = await self._score_mutations(session, tenant_id, all_mutations, since_days)

        for mutation in scored:
            session.add(mutation)

        await session.commit()

        logger.info(
            "Evolution complete for tenant %s: %s mutations proposed",
            tenant_id,
            len(scored),
        )

        return {
            "tenant_id": tenant_id,
            "mutations_created": len(scored),
            "recurring_failures": len(analysis["recurring_failures"]),
            "avg_latency_ms": analysis["avg_latency_ms"],
            "avg_token_count": analysis["avg_token_count"],
        }

    async def _score_mutations(
        self,
        session: AsyncSession,
        tenant_id: str,
        mutations: list[ProposedMutation],
        since_days: int,
    ) -> list[ProposedMutation]:
        """Compute Pareto score for each mutation.

        Objectives:
        - Maximize success_rate_delta (improvement over baseline)
        - Minimize token_delta (don't bloat prompts)

        Score = w1 * success_rate_delta - w2 * token_delta
        """
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)

        # Resolve tenant_id to UUID for DB queries
        tid = self._resolve_tid(tenant_id)

        # Baseline metrics
        stmt = (
            select(func.avg(ExecutionTrace.token_count), func.avg(ExecutionTrace.latency_ms))
            .where(ExecutionTrace.tenant_id == tid)
            .where(ExecutionTrace.created_at >= cutoff)
        )
        result = await session.execute(stmt)
        avg_tokens, avg_latency = result.one_or_none() or (0, 0)

        baseline_success = await self._baseline_success_rate(session, tid, cutoff)

        scored: list[ProposedMutation] = []
        for mutation in mutations:
            # Token delta: rough estimate based on proposed value length
            proposed_tokens = len(mutation.proposed_value.split())
            token_delta = proposed_tokens / max(avg_tokens or 1, 1)

            # Heuristic success delta: prompt mutations target failures = higher expected impact
            if mutation.mutation_type == "prompt":
                expected_success_delta = 0.15  # heuristic: prompt fixes help
            else:
                expected_success_delta = 0.10

            # Pareto score: higher is better
            w1, w2 = 1.0, 0.05
            mutation.pareto_score = w1 * expected_success_delta - w2 * token_delta
            mutation.success_rate_delta = expected_success_delta
            mutation.token_delta = token_delta
            scored.append(mutation)

        # Sort by Pareto score descending
        scored.sort(key=lambda m: m.pareto_score, reverse=True)
        return scored

    async def _baseline_success_rate(
        self,
        session: AsyncSession,
        tenant_id: Any,
        cutoff: Any,
    ) -> float:
        tid = self._resolve_tid(tenant_id) if isinstance(tenant_id, str) else tenant_id
        stmt_total = (
            select(func.count())
            .where(ExecutionTrace.tenant_id == tid)
            .where(ExecutionTrace.created_at >= cutoff)
        )
        stmt_success = (
            select(func.count())
            .where(ExecutionTrace.tenant_id == tid)
            .where(ExecutionTrace.created_at >= cutoff)
            .where(ExecutionTrace.success == True)
        )
        total_result = await session.execute(stmt_total)
        success_result = await session.execute(stmt_success)
        total = total_result.scalar() or 0
        successes = success_result.scalar() or 0
        if total == 0:
            return 1.0
        return successes / total

    @staticmethod
    def _resolve_tid(tenant_id: Any) -> Any:
        import uuid
        if isinstance(tenant_id, uuid.UUID):
            return tenant_id
        try:
            return uuid.UUID(tenant_id)
        except (ValueError, TypeError):
            return tenant_id
