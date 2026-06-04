"""Integration test: CourtPay agent execution wired to CortexMem."""

import pytest
from unittest.mock import MagicMock

from cortexmem.manager import MemoryManager
from cortexmem.stores.qdrant import QdrantVectorStore
from app.agent.execution.reflection import reflect_on_run
from app.agent.execution.loop import _prepare_run_core


class FakeEmbedder:
    async def embed(self, text: str):
        import hashlib
        h = hashlib.sha256(text.encode()).digest()
        return [(b / 127.5) - 1.0 for b in h[:16]]

    async def embed_batch(self, texts: list[str]):
        return [await self.embed(t) for t in texts]


@pytest.fixture
def memory_manager():
    store = QdrantVectorStore(location=":memory:")
    embedder = FakeEmbedder()
    return MemoryManager(store, embedder)


@pytest.fixture
def fake_agent(memory_manager):
    from unittest.mock import AsyncMock
    agent = MagicMock()
    agent.session_state = {"tenant_id": "t1", "member_id": "m1"}
    agent.context = {"memory_manager": memory_manager}
    agent.aget_session = AsyncMock(return_value=MagicMock(session_data={}))
    return agent


@pytest.mark.asyncio
async def test_full_flow_ingest_and_retrieve(fake_agent, memory_manager):
    mgr = memory_manager
    await mgr.ensure_collections(vector_size=16)
    agent = fake_agent
    agent.context = {"memory_manager": mgr}

    # Simulate a completed agent run
    run_output = MagicMock()
    run_output.session_id = "sess-1"
    run_output.messages = []
    run_output.tools = [
        MagicMock(tool_name="create_payment", tool_args={"amount": 100000}, result='{"success": true}', tool_call_error=False),
    ]
    run_output.session_state = {"execution_state": {}}

    # Reflection ingests into memory
    await reflect_on_run(run_output, agent=agent)

    # Verify retrieval returns the stored memory
    results = await mgr.retrieve("lập phiếu chi", member_id="m1", tenant_id="t1", query_type="semantic")
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_loop_injects_memory_context(fake_agent, memory_manager):
    mgr = memory_manager
    await mgr.ensure_collections(vector_size=16)
    agent = fake_agent
    agent.context = {"memory_manager": mgr}

    # Pre-seed memory
    run_data = {
        "session_id": "sess-2",
        "user_intent": "lập phiếu chi",
        "tools_called": [{"name": "create_payment", "args": {}, "success": True}],
        "final_response": "done",
        "success": True,
    }
    await mgr.ingest(run_data, member_id="m1", tenant_id="t1")

    # Prepare run with user intent matching seeded memory
    messages = [MagicMock(role="user", content="lập phiếu chi")]
    prepared, session_state, _, _ = await _prepare_run_core(
        agent=agent,
        session_id="sess-2",
        messages=messages,
        base_state={"tenant_id": "t1", "member_id": "m1"},
    )

    assert "cortexmem_context" in session_state
    ctx = session_state["cortexmem_context"]
    assert "personalized_facts" in ctx
    assert "similar_episodes" in ctx
    assert "relevant_skills" in ctx


@pytest.mark.asyncio
async def test_ghost_memory_flow(fake_agent, memory_manager):
    mgr = memory_manager
    await mgr.ensure_collections(vector_size=16)
    agent = fake_agent
    agent.context = {"memory_manager": mgr}

    # Simulate run with failure then recovery
    run_output = MagicMock()
    run_output.session_id = "sess-3"
    run_output.messages = []
    run_output.tools = [
        MagicMock(tool_name="create_payment", tool_args={"amount": 100000}, result='{"success": false, "message": "fail"}', tool_call_error=True),
        MagicMock(tool_name="retry_payment", tool_args={"amount": 50000}, result='{"success": true}', tool_call_error=False),
    ]
    run_output.session_state = {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "attempts": 1,
            }
        }
    }

    await reflect_on_run(run_output, agent=agent)

    ghosts = await mgr.retrieve("payment failure", member_id="m1", tenant_id="t1", query_type="ghost")
    assert len(ghosts) >= 1
    assert any("Failure:" in g["content"] for g in ghosts)
