"""Pattern analysis for self-evolution."""

from collections import Counter
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evolution import ExecutionTrace


class PatternAnalyzer:
    """Analyze execution traces to find failure patterns and success correlations."""

    async def analyze(
        self,
        session: AsyncSession,
        tenant_id: str,
        since_days: int = 7,
        min_occurrences: int = 3,
    ) -> dict[str, Any]:
        """Return structured analysis of recent traces.

        Returns dict with keys:
        - recurring_failures: list of {tool, error_hint, count}
        - skill_success_rates: dict of skill_name -> success_rate
        - prompt_sections_needing_work: list of str
        - avg_latency_ms: float
        - avg_token_count: float
        """
        import uuid
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)

        # Ensure tenant_id is a UUID object for proper binding with custom UUID type
        tid: uuid.UUID | str = tenant_id
        if isinstance(tenant_id, str):
            try:
                tid = uuid.UUID(tenant_id)
            except ValueError:
                pass

        stmt = (
            select(ExecutionTrace)
            .where(ExecutionTrace.tenant_id == tid)
            .where(ExecutionTrace.created_at >= cutoff)
        )
        result = await session.execute(stmt)
        traces = result.scalars().all()

        if not traces:
            return {
                "recurring_failures": [],
                "skill_success_rates": {},
                "prompt_sections_needing_work": [],
                "avg_latency_ms": 0.0,
                "avg_token_count": 0.0,
            }

        # Recurring failures
        failure_counter: Counter[tuple[str, str | None]] = Counter()
        skill_outcomes: dict[str, list[bool]] = {}
        latencies: list[int] = []
        tokens: list[int] = []

        for trace in traces:
            if trace.latency_ms:
                latencies.append(trace.latency_ms)
            if trace.token_count:
                tokens.append(trace.token_count)

            tools = trace.tools_called or []
            for tool in tools:
                if not tool.get("success", True):
                    key = (tool.get("name", "unknown"), tool.get("error_hint"))
                    failure_counter[key] += 1

                # Track skill correlation if available in reflection
                skill = tool.get("skill")
                if skill:
                    if skill not in skill_outcomes:
                        skill_outcomes[skill] = []
                    skill_outcomes[skill].append(tool.get("success", True))

        recurring_failures = [
            {"tool": tool, "error_hint": hint, "count": count}
            for (tool, hint), count in failure_counter.most_common(10)
            if count >= min_occurrences
        ]

        skill_success_rates = {
            skill: sum(outcomes) / len(outcomes)
            for skill, outcomes in skill_outcomes.items()
            if len(outcomes) >= min_occurrences
        }

        # Identify prompt sections needing work:
        # If a specific tool fails often, the prompt section guiding that tool may need work
        prompt_sections = []
        for fail in recurring_failures:
            prompt_sections.append(f"tool_guidance:{fail['tool']}")

        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
        avg_tokens = sum(tokens) / len(tokens) if tokens else 0.0

        return {
            "recurring_failures": recurring_failures,
            "skill_success_rates": skill_success_rates,
            "prompt_sections_needing_work": prompt_sections,
            "avg_latency_ms": avg_latency,
            "avg_token_count": avg_tokens,
        }
