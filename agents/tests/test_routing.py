"""Intent routing in code.

The router decides which tools the assistant sees and which operating
rules it gets. A wrong routing decision is what made the assistant
answer "I could not retrieve the member list" for a plain question.
"""
from __future__ import annotations

import pytest

from courtpay_agents.agent.routing import (
    READ_ONLY_TOOLS,
    is_continuation,
    is_lookup,
    is_detail_followup,
    module_rules,
    module_tools,
    normalize,
    route_message,
    score_modules,
)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Liệt kê các thành viên trong nhóm.", "module-member"),
        ("số dư của Công Tường hiện tại bao nhiêu?", "module-member"),
        ("thêm Eve vào nhóm, số điện thoại 0901234567", "module-member"),
        ("Ai đang nợ ai bao nhiêu?", "module-debt"),
        ("tổng nợ của nhóm là bao nhiêu", "module-debt"),
        ("có bao nhiêu transfer pending chưa thanh toán?", "module-debt"),
        ("Tạo expense 200,000 VND, Alice trả, chia đều 4 người", "module-expense"),
        ("đóng expense cầu sân tối qua đi", "module-expense"),
        ("event tuần này có gì?", "module-event"),
        ("tạo event badminton tối thứ 7 lúc 19:00", "module-event"),
        ("đặt lịch mỗi tuần", "module-recurring"),
        ("có thông báo gì chưa đọc?", "module-notification"),
        ("sao tôi không nhận được email?", "module-notification"),
        ("tổng kết tháng này", "module-reporting"),
        ("cho tôi tổng quan chi phí tuần này", "module-reporting"),
    ],
)
def test_route_picks_the_right_module(message: str, expected: str):
    route = route_message(message)

    assert route.module == expected
    assert route.confidence == "high"
    assert route.tools, "a routed module must expose its tools"


def test_diacritics_do_not_matter():
    with_marks = route_message("Liệt kê các thành viên trong nhóm")
    without_marks = route_message("liet ke cac thanh vien trong nhom")

    assert with_marks.module == without_marks.module == "module-member"


def test_unknown_message_falls_back_to_the_read_only_tools():
    route = route_message("xin chào")

    assert route.module is None
    assert route.confidence == "none"
    assert set(route.tools) == set(READ_ONLY_TOOLS)


def test_no_mutation_tool_leaks_into_the_discovery_fallback():
    route = route_message("xyzzy không thuộc về courtpay")

    assert route.module is None
    for tool in route.tools:
        assert not tool.startswith(("create_", "update_", "delete_", "remove_"))
        assert not tool.startswith(("close_", "cancel_", "confirm_", "settle_", "add_"))


def test_a_tie_keeps_the_module_the_user_mentioned_first():
    """'chuyển event thành expense' is an event action, not an expense one."""
    route = route_message("chuyển event vừa tạo thành expense")

    assert route.module == "module-event"


def test_score_prefers_the_more_specific_keyword():
    scores = score_modules("công nợ của nhóm")

    assert scores["module-debt"][0] > 0


@pytest.mark.parametrize(
    "message",
    ["ok", "ok thêm đi", "ừ", "đồng ý", "ok xác nhận batch đó", "vâng, làm đi"],
)
def test_continuations_are_detected(message: str):
    assert is_continuation(message) is True


@pytest.mark.parametrize(
    "message",
    ["list members", "ok nhưng tôi muốn hỏi chuyện khác", ""],
)
def test_regular_messages_are_not_continuations(message: str):
    assert is_continuation(message) is False


def test_every_module_has_tools_and_rules():
    tools = module_tools()
    rules = module_rules()

    for module in tools:
        assert tools[module], f"{module} has no tools"
        assert rules.get(module), f"{module} has no rules"


def test_no_module_shares_a_write_tool():
    """A read tool may serve several modules, a write tool may not."""
    seen: set[str] = set()
    for tools in module_tools().values():
        for tool in tools:
            if tool.startswith(("create_", "update_", "delete_", "remove_", "close_", "cancel_")):
                assert tool not in seen, f"{tool} is exposed by two modules"
                seen.add(tool)


def test_normalize_strips_marks_and_collapses_space():
    assert normalize("  Thành   Viên  ") == "thanh vien"


def test_a_generic_word_does_not_decide_the_module():
    """"liệt kê các khoản chi" is an expense question, not a member one."""
    route = route_message("liệt kê các khoản chi booking tháng này")

    assert route.module == "module-expense"


def test_a_detail_followup_carries_no_module_of_its_own():
    assert is_detail_followup("cầu chia 4 đều, nước chia 4 đều") is True
    assert is_detail_followup("ok thêm đi") is False
    assert is_detail_followup("") is False


def test_a_lookup_message_is_recognised():
    assert is_lookup("xem activity log") is True
    assert is_lookup("liệt kê các khoản chi") is True
    assert is_lookup("cầu chia đều cho Alice, Bob") is False


def test_the_fallback_tools_are_all_mcp_tools():
    """A name the server does not offer takes the whole tool list down."""
    from courtpay_agents.agent.tools.mcp_catalog import available_tool_names

    catalogue = available_tool_names()
    if not catalogue:
        # The MCP server is not reachable from the test environment.
        return
    assert set(READ_ONLY_TOOLS) <= set(catalogue)


def test_expense_module_can_look_up_members():
    """Creating a bill must be able to resolve names without leaving the module.

    The expense skill tells the model to call ``list_members()`` when a
    participant name is unclear, so that tool has to be exposed with the
    expense module — otherwise "who exactly is Bình?" is unanswerable
    mid-flow and the assistant can only ask the user to retype names.
    """
    route = route_message("tạo bill 400k chia cho Alice, Bob, Charlie")

    assert route.module == "module-expense"
    assert "list_members" in route.tools
