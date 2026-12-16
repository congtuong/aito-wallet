# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""The run should reach the vector store with its tool calls intact.

EngramBuilder reads ``tools_called``. The producer used to send
``tool_calls``, so every stored episode claimed no tool ran — which is also
what the "Similar past" block showed the model.
"""

import pytest

from cortexmem.engram import EngramBuilder
from courtpay_agents.agent.execution.reflection_memory import _engram_run_data


@pytest.mark.asyncio
async def test_engram_keeps_the_tool_sequence_and_args():
    tool_summary = [
        {"name": "get_my_debts_by_creditor", "args": {}, "success": True, "error_hint": None},
        {"name": "get_balance", "args": {"name": "me"}, "success": True, "error_hint": None},
    ]
    run_data = _engram_run_data(
        {"user_intent": "tôi nợ ai", "final_response": "Bạn nợ An 100,000 VND", "success": True},
        tool_summary,
    )

    engram = await EngramBuilder.build(run_data, member_id="m", tenant_id="t")

    assert [name for name, _ in engram.procedural.tool_sequence] == [
        "get_my_debts_by_creditor",
        "get_balance",
    ]
    assert [t["name"] for t in engram.episodic.tools_called] == [
        "get_my_debts_by_creditor",
        "get_balance",
    ]
