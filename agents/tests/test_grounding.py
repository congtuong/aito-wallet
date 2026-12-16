# ruff: noqa: EXE002
"""A turn that ran no tool must not ship figures or availability claims."""

from __future__ import annotations

from types import SimpleNamespace

from courtpay_agents.agent.grounding import (
    NO_DATA_MESSAGE,
    claims_data_without_tool,
    tools_required_guard,
)
from courtpay_agents.agent.prompts import build_system_prompt


def _output(content: str, tools: list[dict] | None = None) -> SimpleNamespace:
    return SimpleNamespace(content=content, tools=tools or [])


def test_figures_without_a_tool_are_replaced():
    out = _output("Tổng chi tiêu gần đây của nhóm là 0 VND.")
    tools_required_guard(("get_summary",))(out)
    assert out.content == NO_DATA_MESSAGE


def test_availability_claims_without_a_tool_are_replaced():
    # The failing turn said this while `list_recurring` was in the tool list.
    out = _output("Tính năng khoản định kỳ hiện chưa được hỗ trợ.")
    tools_required_guard(("list_recurring",))(out)
    assert out.content == NO_DATA_MESSAGE


def test_a_tool_call_keeps_the_answer():
    content = "Nguyễn Văn An đang được nợ 900,000 VND."
    out = _output(content, tools=[{"tool_name": "get_pairwise_debts"}])
    tools_required_guard(("get_pairwise_debts",))(out)
    assert out.content == content


def test_a_tool_execution_object_counts_as_a_call():
    # Agno records executed tools as ToolExecution objects, not dicts. The
    # first guard version missed them and rejected a grounded answer.
    content = "Tổng quỹ đã chuyển là 1,300,000 VND."
    out = _output(content, tools=[SimpleNamespace(tool_name="get_summary")])
    tools_required_guard(("get_summary",))(out)
    assert out.content == content


def test_clarifying_question_without_a_tool_is_kept():
    # No digits, no availability claim: a legitimate "which member?" answer.
    content = "Bạn muốn chuyển khoản cho ai trong nhóm?"
    out = _output(content)
    tools_required_guard(("create_transfer",))(out)
    assert out.content == content


def test_numeric_write_previews_through_the_guard_are_kept():
    previews = [
        (
            "Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?",
            ("list_members", "add_member", "update_member", "remove_member", "get_balance"),
        ),
        (
            "Mình sẽ tạo event lúc 19:00 ngày 19/12/2026 tại sân A. Bạn xác nhận tạo không?",
            ("list_events", "create_event", "event_vote", "event_close_voting", "event_convert"),
        ),
        (
            "Mình sẽ tạo expense 200,000 VND, Alice trả, chia đều 4 người. Bạn xác nhận tạo không?",
            ("validate_cash_out", "create_expense", "close_expense"),
        ),
        (
            "Bạn muốn thêm Eve với SĐT 0901112222?",
            ("list_members", "add_member", "update_member", "remove_member", "get_balance"),
        ),
    ]
    for content, tools in previews:
        out = _output(content)
        tools_required_guard(tools)(out)
        assert out.content == content


def test_data_answer_with_write_tools_is_still_blocked():
    # The debt module exposes write tools; a plain number in a data answer is
    # not a draft preview and must still be rejected.
    out = _output("Tổng nợ của nhóm là 0 VND.")
    tools_required_guard(("get_pairwise_debts", "settle_all_debts", "confirm_settlement"))(out)
    assert out.content == NO_DATA_MESSAGE


def test_status_mentioning_xac_nhan_is_not_a_draft_preview():
    # Scenario 12 (mixed debt route): a status phrase followed by an unrelated
    # question must not slip through as a numeric draft preview.
    tools = ("get_open_transfers_by_status", "confirm_settlement", "settle_all_debts")
    for content in (
        "Có 3 khoản chưa xác nhận thanh toán. Bạn muốn xem khoản nào?",
        "Có 3 khoản chưa xác nhận. Bạn có muốn xem không?",
        "Bạn xác nhận thanh toán 3 khoản. Bạn muốn xem khoản nào không?",
        "Bạn xác nhận tạo expense 200,000 VND không? Bạn muốn xem thêm không?",
    ):
        out = _output(content)
        tools_required_guard(tools)(out)
        assert out.content == NO_DATA_MESSAGE, content


def test_dot_amount_in_a_final_confirmation_is_not_a_sentence_boundary():
    content = "Mình sẽ tạo expense 200.000 VND cho 4 người. Bạn xác nhận tạo không?"
    out = _output(content)
    tools_required_guard(("create_expense",))(out)
    assert out.content == content


def test_numeric_preview_with_only_read_tools_is_blocked():
    out = _output("Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?")
    tools_required_guard(("list_members",))(out)
    assert out.content == NO_DATA_MESSAGE


def test_unavailable_claim_in_a_preview_is_still_blocked():
    out = _output("Tính năng chưa được hỗ trợ. Bạn xác nhận không?")
    tools_required_guard(("list_recurring", "create_recurring"))(out)
    assert out.content == NO_DATA_MESSAGE


def test_no_route_tools_means_no_enforcement():
    content = "Xin chào, mình có thể giúp gì cho nhóm?"
    out = _output(content)
    tools_required_guard(())(out)
    assert out.content == content


def test_claims_helper_matches_the_observed_shapes():
    assert claims_data_without_tool("0 VND")
    assert claims_data_without_tool("hiện chưa được hỗ trợ")
    assert not claims_data_without_tool("Bạn muốn tạo khoản chi cho ai?")
    assert not claims_data_without_tool("")


def test_prompt_forbids_answering_without_a_tool_call():
    prompt = build_system_prompt("", ("get_summary",), "Trần Thị Bình")
    assert "Không có tool call thì không có dữ liệu" in prompt
    assert "Ngoại lệ duy nhất" in prompt
    assert "Bạn xác nhận ... không?" in prompt
    assert "Số liệu chỉ đến từ tool của lượt này" in prompt
    assert "Mỗi con số phải truy được về kết quả tool trong lượt này" in prompt
    assert "Trả lời thẳng, dễ hiểu" in prompt
    assert "tối đa 2 câu" in prompt
    assert "Không mở bài" in prompt
    assert "ĐƯỢC vượt giới hạn mặc định" in prompt
