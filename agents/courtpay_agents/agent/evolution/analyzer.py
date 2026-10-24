"""Pattern analysis for self-evolution."""

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.models.evolution import ExecutionTrace


def _resolve_tenant_id(tenant_id: str) -> Any:
    """Ensure tenant_id is a UUID object for proper binding with custom UUID type."""
    import uuid

    tid: uuid.UUID | str = tenant_id
    if isinstance(tenant_id, str):
        try:
            tid = uuid.UUID(tenant_id)
        except ValueError:
            pass
    return tid


def _accumulate_tool_outcome(
    tool: dict[str, Any],
    failure_counter: Counter,
    skill_outcomes: dict[str, list[bool]],
) -> None:
    """Record one tool call: failures and skill correlation."""
    if not tool.get("success", True):
        key = (tool.get("name", "unknown"), tool.get("error_hint"))
        failure_counter[key] += 1

    # Track skill correlation if available in reflection
    skill = tool.get("skill")
    if skill:
        if skill not in skill_outcomes:
            skill_outcomes[skill] = []
        skill_outcomes[skill].append(tool.get("success", True))


def _accumulate_trace_metrics(
    trace: Any,
    failure_counter: Counter,
    skill_outcomes: dict[str, list[bool]],
    latencies: list[int],
    tokens: list[int],
) -> None:
    """Record one trace: latency, token count and its tool calls."""
    if trace.latency_ms:
        latencies.append(trace.latency_ms)
    if trace.token_count:
        tokens.append(trace.token_count)

    tools = trace.tools_called or []
    for tool in tools:
        _accumulate_tool_outcome(tool, failure_counter, skill_outcomes)


def _collect_trace_metrics(
    traces: Any,
) -> tuple[Counter, dict[str, list[bool]], list[int], list[int]]:
    """Aggregate failure counts, skill outcomes, latencies and token counts."""
    failure_counter: Counter[tuple[str, str | None]] = Counter()
    skill_outcomes: dict[str, list[bool]] = {}
    latencies: list[int] = []
    tokens: list[int] = []

    for trace in traces:
        _accumulate_trace_metrics(
            trace, failure_counter, skill_outcomes, latencies, tokens
        )

    return failure_counter, skill_outcomes, latencies, tokens


def _build_recurring_failures(
    failure_counter: Counter,
    min_occurrences: int,
) -> list[dict[str, Any]]:
    """Tools that failed at least `min_occurrences` times (top 10)."""
    return [
        {"tool": tool, "error_hint": hint, "count": count}
        for (tool, hint), count in failure_counter.most_common(10)
        if count >= min_occurrences
    ]


def _build_skill_success_rates(
    skill_outcomes: dict[str, list[bool]],
    min_occurrences: int,
) -> dict[str, float]:
    """Success rate per skill, for skills seen at least `min_occurrences` times."""
    return {
        skill: sum(outcomes) / len(outcomes)
        for skill, outcomes in skill_outcomes.items()
        if len(outcomes) >= min_occurrences
    }


def _build_prompt_sections(recurring_failures: list[dict[str, Any]]) -> list[str]:
    """Identify prompt sections needing work.

    If a specific tool fails often, the prompt section guiding that tool may
    need work.
    """
    prompt_sections = []
    for fail in recurring_failures:
        prompt_sections.append(f"tool_guidance:{fail['tool']}")
    return prompt_sections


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
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)

        tid = _resolve_tenant_id(tenant_id)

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

        (
            failure_counter,
            skill_outcomes,
            latencies,
            tokens,
        ) = _collect_trace_metrics(traces)

        recurring_failures = _build_recurring_failures(failure_counter, min_occurrences)
        skill_success_rates = _build_skill_success_rates(skill_outcomes, min_occurrences)
        prompt_sections = _build_prompt_sections(recurring_failures)

        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
        avg_tokens = sum(tokens) / len(tokens) if tokens else 0.0

        return {
            "recurring_failures": recurring_failures,
            "skill_success_rates": skill_success_rates,
            "prompt_sections_needing_work": prompt_sections,
            "avg_latency_ms": avg_latency,
            "avg_token_count": avg_tokens,
        }
