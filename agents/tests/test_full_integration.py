"""End-to-end integration test for agent lifecycle."""

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.evolution.engine import EvolutionEngine
from app.agent.execution.reflection import reflect_on_run
from app.agent.evolution.tracer import TraceLogger
from app.agent.memory.setup import get_memory_manager
from app.models.evolution import ExecutionTrace, ProposedMutation
from app.models.agent_session import AgentSession
from cortexmem.dream import DreamPhase, DreamReport
from cortexmem.manager import MemoryManager
from cortexmem.retriever import Retriever
from cortexmem.skill_extractor import SkillExtractor
from cortexmem.stores.qdrant import QdrantVectorStore


class FakeEmbedder:
    async def embed(self, text: str):
        import hashlib
        h = hashlib.sha256(text.encode()).digest()
        return [(b / 127.5) - 1.0 for b in h[:16]]

    async def embed_batch(self, texts: list[str]):
        return [await self.embed(t) for t in texts]


@pytest.fixture
def fake_run_output():
    """Simulated Agno run output with tool calls."""
    out = MagicMock()
    out.run_id = "run-1"
    out.session_id = "session-1"
    out.messages = [
        MagicMock(role="user", content="tạo khoản chi mới"),
        MagicMock(role="assistant", content="Đã tạo khoản chi thành công"),
    ]

    tool1 = MagicMock()
    tool1.tool_name = "brainstorm-cases"
    tool1.tool_args = {}
    tool1.result = json.dumps({"success": True})
    tool1.tool_call_error = False

    tool2 = MagicMock()
    tool2.tool_name = "create_expense"
    tool2.tool_args = {"amount": 200000}
    tool2.result = json.dumps({"success": False, "message": "missing members"})
    tool2.tool_call_error = False

    tool3 = MagicMock()
    tool3.tool_name = "list_members"
    tool3.tool_args = {}
    tool3.result = json.dumps({"success": True, "data": []})
    tool3.tool_call_error = False

    tool4 = MagicMock()
    tool4.tool_name = "create_expense"
    tool4.tool_args = {"amount": 200000, "members": ["m1"]}
    tool4.result = json.dumps({"success": True})
    tool4.tool_call_error = False

    out.tools = [tool1, tool2, tool3, tool4]
    out.session_state = {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "attempts": 1,
            }
        }
    }
    return out


@pytest.fixture
def fake_agent():
    agent = MagicMock()
    agent.session_state = {
        "tenant_id": str(TEST_TID),
        "member_id": str(TEST_MID),
    }
    agent.context = {"memory_manager": None}
    agent.instructions = []
    agent._base_instructions = []
    return agent


TEST_TID = uuid.uuid4()
TEST_MID = uuid.uuid4()


@pytest.mark.asyncio
async def test_full_lifecycle(
    db_session: AsyncSession,
    fake_run_output,
    fake_agent,
):
    """End-to-end: run -> reflection -> trace -> memory -> dream -> evolution."""

    # 1. Setup CortexMem with in-memory Qdrant
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    memory_manager = MemoryManager(store, embedder)
    await memory_manager.ensure_collections(vector_size=16)

    # Inject memory manager into agent context
    fake_agent.context["memory_manager"] = memory_manager

    # 2. Run reflection hook
    await reflect_on_run(fake_run_output, agent=fake_agent, session=db_session)

    # 3. Verify execution trace was logged
    result = await db_session.execute(
        select(ExecutionTrace).where(ExecutionTrace.session_id == "session-1")
    )
    traces = result.scalars().all()
    assert len(traces) == 1
    trace = traces[0]
    assert trace.success is False  # one tool failed
    assert trace.user_intent == "tạo khoản chi mới"
    assert len(trace.tools_called or []) == 4

    # 4. Verify CortexMem ingestion
    # Retrieve episodic memories
    episodes = await memory_manager.retrieve(
        query="tạo khoản chi", member_id=str(TEST_MID), tenant_id=str(TEST_TID), query_type="episodic", k=5
    )
    assert len(episodes) >= 1

    # Retrieve semantic memories
    semantic = await memory_manager.retrieve(
        query="expense", member_id=str(TEST_MID), tenant_id=str(TEST_TID), query_type="semantic", k=5
    )
    assert len(semantic) >= 1

    # 5. Verify ghost memory (failure + recovery)
    ghosts = await memory_manager.retrieve(
        query="missing members", member_id=str(TEST_MID), tenant_id=str(TEST_TID), query_type="ghost", k=5
    )
    assert len(ghosts) >= 1

    # 6. Run DreamPhase
    retriever = Retriever(store)
    extractor = SkillExtractor(retriever, embedder)
    dream = DreamPhase(memory_manager, extractor)

    report = await dream.dream(member_id=str(TEST_MID), tenant_id=str(TEST_TID))
    assert isinstance(report, DreamReport)
    assert report.member_id == str(TEST_MID)
    assert report.tenant_id == str(TEST_TID)
    assert report.engrams_replayed >= 1
    assert report.memories_pruned == 0  # fresh memory, not decayed

    # 7. Seed additional traces with same failure for recurring detection
    tracer = TraceLogger()
    for _ in range(4):
        await tracer.log(
            db_session,
            tenant_id=TEST_TID,
            member_id=TEST_MID,
            session_id="session-fail",
            user_intent="tạo khoản chi mới",
            tools_called=[
                {"name": "create_expense", "success": False, "error_hint": "missing members"}
            ],
            success=False,
            token_count=500,
            latency_ms=200,
        )

    # 8. Run EvolutionEngine
    engine = EvolutionEngine()
    evo_report = await engine.evolve(db_session, TEST_TID, since_days=7)

    assert evo_report["tenant_id"] == TEST_TID
    assert evo_report["recurring_failures"] >= 1  # create_expense failed

    # 8. Verify proposed mutations exist
    result = await db_session.execute(
        select(ProposedMutation).where(ProposedMutation.tenant_id == TEST_TID)
    )
    mutations = result.scalars().all()
    assert len(mutations) >= 1
    assert mutations[0].status == "pending"
    assert mutations[0].pareto_score > 0


@pytest.mark.asyncio
async def test_memory_prune_after_decay(
    db_session: AsyncSession,
):
    """DreamPhase should prune old decayed memories."""
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    memory_manager = MemoryManager(store, embedder)
    await memory_manager.ensure_collections(vector_size=16)

    # Ingest an old memory with past created_at
    # We can't easily set created_at on ingest, so we'll test the prune logic directly
    run_data = {
        "session_id": "s-old",
        "user_intent": "old task",
        "tools_called": [{"name": "pay", "args": {}, "success": True}],
        "success": True,
    }
    await memory_manager.ingest(run_data, "m-old", "t-old")

    # Fresh memory should NOT be pruned
    pruned = await memory_manager.prune("m-old", "t-old", threshold=0.9)
    assert pruned == 0

    # With threshold=1.1, everything should be pruned (fresh memory score ~1.0)
    pruned = await memory_manager.prune("m-old", "t-old", threshold=1.1)
    assert pruned >= 1


@pytest.mark.asyncio
async def test_retrieval_injects_context_into_agent(
    db_session: AsyncSession,
):
    """_inject_memory_context should retrieve and inject memory into agent instructions."""
    from app.agent.execution.loop import _inject_memory_context

    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    memory_manager = MemoryManager(store, embedder)
    await memory_manager.ensure_collections(vector_size=16)

    # Seed memory
    await memory_manager.ingest(
        {
            "session_id": "s1",
            "user_intent": "tạo chi phí",
            "tools_called": [{"name": "create_expense", "args": {}, "success": True}],
            "success": True,
        },
        "m1",
        "t1",
    )

    agent = MagicMock()
    agent.context = {"memory_manager": memory_manager}
    agent.session_state = {"tenant_id": "t1", "member_id": "m1"}
    agent.instructions = ["base prompt"]
    agent._base_instructions = None

    session_state = {}
    await _inject_memory_context(agent, "tạo chi phí mới", session_state)

    assert "cortexmem_context" in session_state
    assert len(session_state["cortexmem_context"]["similar_episodes"]) >= 1
