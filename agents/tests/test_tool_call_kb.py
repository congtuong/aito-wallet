# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""The tool-call knowledge base: shapes, masking, dedupe, selection."""

import json

import pytest
from sqlalchemy import select

from courtpay_agents.agent.tool_call_kb import (
    arg_shape,
    intent_features,
    mask_args,
    record_tool_calls,
    render_tool_examples,
    select_tool_examples,
)
from courtpay_agents.models.tool_call_example import ToolCallExample


def _maker():
    # conftest's autouse fixture points the app's maker at the test engine.
    from courtpay_agents import database

    return database.async_session_maker


# --- masking ---


def test_masking_keeps_contract_values_and_hides_data():
    masked = mask_args(
        {
            "created_by_name": "Nguyễn Văn An",
            "title": "Tiền sân tháng 11",
            "total_amount": 500000,
            "split_type": "equal",
            "participant_names": ["An", "Bình", "Châu", "Dũng"],
            "custom_splits": {"An": 300000, "Bình": 200000},
        }
    )

    assert masked["created_by_name"] == "<text>"
    assert masked["title"] == "<text>"
    assert masked["total_amount"] == 0
    # Contract literals teach the valid enum values; keep them.
    assert masked["split_type"] == "equal"
    assert masked["participant_names"] == ["<text>", "<text>", "<text>"]
    assert masked["custom_splits"] == {"<key_1>": 0, "<key_2>": 0}
    assert arg_shape(masked) == (
        "created_by_name,custom_splits,participant_names,split_type,title,total_amount"
    )


def test_mask_tolerates_non_dict_args():
    assert mask_args(None) == {}
    assert arg_shape(mask_args(None)) == "()"


# --- recording ---


@pytest.mark.asyncio
async def test_record_dedupes_by_shape_and_skips_failures(db_session):
    calls = [
        {"name": "get_balance", "args": {"name": "An"}, "success": True},
        {"name": "get_balance", "args": {"name": "Bình"}, "success": True},
        {"name": "settle_all_debts", "args": {"to_member_identifier": "An"}, "success": False},
        {"name": "delegate_task_to_member", "args": {"task": "x"}, "success": True},
        # No arguments: nothing to teach, and it would shadow the call that
        # does pass `name`.
        {"name": "get_balance", "args": {}, "success": True},
    ]

    await record_tool_calls(calls, "tôi nợ ai bao nhiêu", _maker())
    await record_tool_calls(calls, "tôi nợ ai bao nhiêu", _maker())

    rows = (await db_session.execute(select(ToolCallExample))).scalars().all()
    assert [r.tool_name for r in rows] == ["get_balance"]
    row = rows[0]
    assert row.arg_shape == "name"
    # Two calls per run, two runs: one row that counts all four.
    assert row.success_count == 4
    assert row.args_example == {"name": "<text>"}
    # Features only: no sentence, no name.
    assert row.intent_features == "debt"


# --- selection + rendering ---


@pytest.mark.asyncio
async def test_selection_prefers_matching_intent_and_only_given_tools(db_session):
    await record_tool_calls(
        [{"name": "create_expense", "args": {"title": "sân", "total_amount": 1}, "success": True}],
        "tạo khoản chi tiền sân",
        _maker(),
    )
    await record_tool_calls(
        [{"name": "get_balance", "args": {"name": "An"}, "success": True}],
        "số dư của thành viên",
        _maker(),
    )
    await record_tool_calls(
        [{"name": "list_events", "args": {"search": "sân 3"}, "success": True}],
        "sự kiện sắp tới",
        _maker(),
    )

    hits = await select_tool_examples(
        ["create_expense", "get_balance"], "số dư của An", _maker()
    )

    # list_events is not offered this turn; the balance example outranks the
    # expense one for a balance question.
    assert [h.tool_name for h in hits] == ["get_balance", "create_expense"]

    block = render_tool_examples(hits)
    assert "## Tool call examples" in block
    assert 'get_balance({"name":"<text>"})' in block


def test_intent_features_keep_no_free_text():
    features = intent_features("Số dư của Nguyễn Văn Sentinel là 987654321 VND")
    assert features == "balance"


@pytest.mark.asyncio
async def test_stored_row_and_prompt_exclude_name_and_amount(db_session):
    """A sentinel name and amount must not survive into the KB or the prompt."""
    sentinel_name = "Nguyễn Văn Sentinel"
    sentinel_amount = "987654321"
    await record_tool_calls(
        [{"name": "get_balance", "args": {"name": sentinel_name}, "success": True}],
        f"Số dư của {sentinel_name} là {sentinel_amount} VND",
        _maker(),
    )

    rows = (await db_session.execute(select(ToolCallExample))).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    stored = " ".join(
        [row.tool_name, row.arg_shape, row.intent_features, json.dumps(row.args_example, ensure_ascii=False)]
    )
    assert sentinel_name not in stored
    assert sentinel_amount not in stored
    assert "Sentinel" not in stored

    block = render_tool_examples(rows)
    assert sentinel_name not in block
    assert sentinel_amount not in block
    assert "get_balance" in block


def test_empty_selection_renders_nothing():
    assert render_tool_examples([]) == ""


@pytest.mark.asyncio
async def test_the_turn_gets_the_block_without_any_memory_backend(db_session):
    """The KB must render when profile store and Qdrant are both off."""
    from types import SimpleNamespace

    from courtpay_agents.agent.execution.loop import _build_memory_block

    await record_tool_calls(
        [{"name": "get_balance", "args": {"name": "An"}, "success": True}],
        "số dư của mình",
        _maker(),
    )
    agent = SimpleNamespace(
        tools=[SimpleNamespace(include_tools=["get_balance"])],
        context={},
        session_state={},
    )

    block = await _build_memory_block(agent, "số dư của mình")

    assert "## Tool call examples" in block
    assert "get_balance" in block


# --- success detection (the KB would learn from failures otherwise) ---


def test_mcp_error_text_is_a_failure():
    from courtpay_agents.agent.execution.reflection_summary import _is_tool_success

    wrapper = (
        "Error from MCP tool 'get_balance': [TextContent(type='text', "
        "text='Error executing tool get_balance', annotations=None, meta=None)]"
    )
    assert _is_tool_success(wrapper) is False
    assert _is_tool_success('{"success": false, "message": "nope"}') is False
    assert _is_tool_success('{"success": true, "data": {}}') is True
    assert _is_tool_success(None) is True


@pytest.mark.asyncio
async def test_tool_call_examples_are_scoped_by_tenant(db_session):
    await record_tool_calls(
        [{"name": "get_balance", "args": {"name": "An"}, "success": True}],
        "số dư của An",
        _maker(),
        tenant_id="tenant-a",
    )
    await record_tool_calls(
        [{"name": "get_balance", "args": {"name": "An"}, "success": True}],
        "số dư của An",
        _maker(),
        tenant_id="tenant-b",
    )

    rows_a = await select_tool_examples(
        ["get_balance"], "số dư của An", _maker(), tenant_id="tenant-a"
    )
    rows_b = await select_tool_examples(
        ["get_balance"], "số dư của An", _maker(), tenant_id="tenant-b"
    )
    rows_other = await select_tool_examples(
        ["get_balance"], "số dư của An", _maker(), tenant_id="tenant-c"
    )

    assert len(rows_a) == 1 and rows_a[0].tenant_id == "tenant-a"
    assert len(rows_b) == 1 and rows_b[0].tenant_id == "tenant-b"
    assert rows_other == []
    all_rows = (await db_session.execute(select(ToolCallExample))).scalars().all()
    assert {row.tenant_id for row in all_rows} == {"tenant-a", "tenant-b"}


async def test_an_mcp_error_call_is_not_stored(db_session):
    calls = [
        {
            "name": "add_member",
            "args": {"name": "Sentinel"},
            "success": True,
            "error_hint": None,
        }
    ]
    # Summary marks it failed even though tool_call_error stayed False.
    from courtpay_agents.agent.execution.reflection_summary import (
        _tool_call_succeeded,
    )
    from types import SimpleNamespace

    tool = SimpleNamespace(
        tool_name="add_member",
        tool_call_error=False,
        result="Error from MCP tool 'add_member': [TextContent(type='text')]",
    )
    calls[0]["success"] = _tool_call_succeeded(tool, tool.result)
    assert calls[0]["success"] is False

    await record_tool_calls(calls, "thêm thành viên", _maker())
    rows = (await db_session.execute(select(ToolCallExample))).scalars().all()
    assert rows == []
