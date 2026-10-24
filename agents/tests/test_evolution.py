"""Tests for self-evolution system."""

import uuid

import pytest
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.models.evolution import ExecutionTrace, ProposedMutation
from courtpay_agents.agent.evolution.tracer import TraceLogger
from courtpay_agents.agent.evolution.analyzer import PatternAnalyzer
from courtpay_agents.agent.evolution.mutator import PromptMutator, SkillMutator
from courtpay_agents.agent.evolution.engine import EvolutionEngine


TEST_TENANT_ID = uuid.uuid4()
TEST_MEMBER_ID = uuid.uuid4()


def _make_trace(
    tenant_id: uuid.UUID | None = None,
    member_id: uuid.UUID | None = None,
    success: bool | None = True,
    tools: list | None = None,
    days_ago: int = 0,
) -> ExecutionTrace:
    trace = ExecutionTrace(
        tenant_id=tenant_id or TEST_TENANT_ID,
        member_id=member_id or TEST_MEMBER_ID,
        session_id="s1",
        user_intent="test",
        success=success,
        created_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
    )
    trace.tools_called = tools or [{"name": "pay", "success": success}]
    return trace


@pytest.mark.asyncio
async def test_tracer_logs_trace(db_session: AsyncSession):
    tracer = TraceLogger()
    tid = uuid.uuid4()
    mid = uuid.uuid4()
    await tracer.log(
        db_session,
        tenant_id=tid,
        member_id=mid,
        session_id="s1",
        user_intent="hello",
        tools_called=[{"name": "pay", "success": True}],
        success=True,
    )

    result = await db_session.execute(
        select(ExecutionTrace).where(ExecutionTrace.tenant_id == tid)
    )
    traces = result.scalars().all()
    assert len(traces) == 1
    assert traces[0].user_intent == "hello"


@pytest.mark.asyncio
async def test_analyzer_finds_recurring_failures(db_session: AsyncSession):
    for i in range(5):
        db_session.add(
            _make_trace(
                success=False,
                tools=[{"name": "pay", "success": False, "error_hint": "timeout"}],
            )
        )
    await db_session.commit()

    analyzer = PatternAnalyzer()
    analysis = await analyzer.analyze(db_session, TEST_TENANT_ID, since_days=7, min_occurrences=3)

    assert len(analysis["recurring_failures"]) == 1
    assert analysis["recurring_failures"][0]["tool"] == "pay"
    assert analysis["recurring_failures"][0]["count"] == 5


@pytest.mark.asyncio
async def test_analyzer_excludes_old_traces(db_session: AsyncSession):
    trace = _make_trace(success=False, days_ago=10)
    db_session.add(trace)
    await db_session.commit()

    analyzer = PatternAnalyzer()
    analysis = await analyzer.analyze(db_session, TEST_TENANT_ID, since_days=7)
    assert analysis["recurring_failures"] == []


@pytest.mark.asyncio
async def test_prompt_mutator_generates_proposals():
    analysis = {
        "recurring_failures": [
            {"tool": "pay", "error_hint": "missing amount", "count": 5}
        ]
    }
    mutator = PromptMutator()
    mutations = mutator.propose("t1", analysis)

    assert len(mutations) == 1
    assert mutations[0].mutation_type == "prompt"
    assert "pay" in mutations[0].reason
    assert "missing amount" in mutations[0].reason


@pytest.mark.asyncio
async def test_skill_mutator_flags_low_success(db_session: AsyncSession):
    analysis = {
        "recurring_failures": [],
        "skill_success_rates": {"expense-recording": 0.3}
    }
    mutator = SkillMutator()
    mutations = mutator.propose("t1", analysis)

    assert len(mutations) == 1
    assert mutations[0].mutation_type == "skill"
    assert mutations[0].target == "expense-recording"


@pytest.mark.asyncio
async def test_evolution_engine_creates_mutations(db_session: AsyncSession):
    traces = []
    for i in range(5):
        traces.append(
            _make_trace(
                success=False,
                tools=[{"name": "pay", "success": False, "error_hint": "timeout"}],
            )
        )
    db_session.add_all(traces)
    await db_session.commit()

    engine = EvolutionEngine()
    report = await engine.evolve(db_session, TEST_TENANT_ID, since_days=7)

    assert report["mutations_created"] >= 1
    assert report["recurring_failures"] == 1

    result = await db_session.execute(
        select(ProposedMutation).where(ProposedMutation.tenant_id == TEST_TENANT_ID)
    )
    mutations = result.scalars().all()
    assert len(mutations) >= 1
    assert mutations[0].status == "pending"
