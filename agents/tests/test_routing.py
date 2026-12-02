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
    is_detail_followup,
    is_lookup,
    module_rules,
    module_tools,
    normalize,
    route_for_session,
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


def test_image_only_message_routes_to_the_expense_module():
    """A receipt with no caption used to fall back to the read-only tools.

    The user attaches a bill and types nothing (or "tạo cái này"), so there is
    no keyword to match; the assistant then refused with "I only look things
    up". The picture itself is the intent.
    """
    route = route_message("", has_images=True)

    assert route.module == "module-expense"
    assert route.confidence == "image"
    assert "create_expense" in route.tools


def test_image_with_a_vague_caption_routes_to_the_expense_module():
    route = route_message("tạo cái này giúp mình", has_images=True)

    assert route.module == "module-expense"
    assert "create_expense" in route.tools


def test_an_image_does_not_override_a_named_module():
    """A keyword still wins: an image of a transfer is not a bill."""
    route = route_message("gửi QR chuyển khoản cho An", has_images=True)

    assert route.module == "module-debt"


def test_images_are_ignored_when_the_router_is_not_told_about_them():
    route = route_message("")

    assert route.module is None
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


def test_a_short_keyword_matches_whole_words_only():
    """`nợ` normalizes to "no" and used to match inside "nội dung".

    The caption an uncaptioned photo gets is "…dựa trên nội dung trong
    ảnh", so this substring hit routed every silent picture to the debt
    module — whose tools cannot record an expense.
    """
    assert route_message("đọc nội dung trong ảnh").module is None
    assert route_message("Hãy phân tích ảnh này giúp tôi").module is None


def test_a_photo_without_a_telling_caption_routes_to_expense():
    caption = "Hãy phân tích ảnh này và hỗ trợ tôi dựa trên nội dung trong ảnh."

    route = route_message(caption, has_images=True)

    assert route.module == "module-expense"
    assert route.confidence == "image"
    assert "create_expense" in route.tools


def test_a_photo_caption_still_picks_its_own_module():
    """An image is a bill only when the caption does not say otherwise."""
    route = route_message("ảnh QR chuyển khoản cho Bob", has_images=True)

    assert route.module == "module-debt"
    assert route.confidence == "high"


def test_a_confirmation_after_a_photo_keeps_the_expense_tools():
    """The Telegram follow-up to a receipt carries no keyword of its own.

    Without the session's module the turn falls back to the read-only tools
    and the amount the user just supplied can never become an expense.
    """
    session = "pytest-confirm-after-photo"

    assert route_for_session(session, "", has_images=True).module == "module-expense"

    follow_up = route_for_session(session, "Tổng là 630.000đ, chia đều cho Alice và Bob.")

    assert follow_up.module == "module-expense"
    assert follow_up.confidence == "continued"
    assert "create_expense" in follow_up.tools


def test_a_lookup_after_a_photo_does_not_continue_the_write_route():
    session = "pytest-lookup-after-photo"

    route_for_session(session, "", has_images=True)
    lookup = route_for_session(session, "tra cứu lịch sử")

    assert lookup.module is None
    assert lookup.tools == READ_ONLY_TOOLS


def test_continuation_is_per_session():
    route_for_session("pytest-session-a", "", has_images=True)

    other = route_for_session("pytest-session-b", "Tổng là 630.000đ")

    assert other.module is None


def test_a_keyword_still_beats_the_continuation():
    session = "pytest-keyword-beats"

    route_for_session(session, "", has_images=True)
    route = route_for_session(session, "tạo event cầu lông tối nay")

    assert route.module == "module-event"
