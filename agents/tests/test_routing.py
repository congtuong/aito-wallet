"""Intent routing in code.

The router decides which tools the assistant sees and which operating
rules it gets. A wrong routing decision is what made the assistant
answer "I could not retrieve the member list" for a plain question.
"""
from __future__ import annotations

import pytest

from courtpay_agents.agent.routing import (
    MODULE_KEYWORDS,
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


def test_every_module_rule_forbids_numbers_without_a_tool_result():
    """The skill body must repeat the turn-local grounding rule."""
    for module, rules in module_rules().items():
        assert "## Số liệu (BẮT BUỘC)" in rules, module
        assert "kết quả tool của **lượt này**" in rules, module
        assert "KHÔNG tự cộng/trừ/tính nhẩm" in rules, module


def test_write_modules_require_intent_and_confirmation_before_writing():
    rules = module_rules()
    for module in (
        "module-expense",
        "module-debt",
        "module-member",
        "module-event",
        "module-recurring",
    ):
        body = rules[module]
        assert "QUY TẮC TOOL GHI" in body, module
        assert "dự định" in body, module
        assert "xác nhận" in body, module
        assert "Bản xem xác nhận BẮT BUỘC rõ record" in body, module
        assert 'KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung' in body, module


def test_expense_confirmation_preview_names_every_record_field():
    body = module_rules()["module-expense"]
    assert "## Bản xem xác nhận (BẮT BUỘC trước mọi tool ghi)" in body
    for field in (
        "tiêu đề",
        "category",
        "tổng tiền",
        "người trả",
        "người tham gia",
        "cách chia",
        "số tiền từng người",
        "các dòng hóa đơn",
        "số lượng × đơn giá",
        "thành tiền",
    ):
        assert field in body, field
    # Receipt preview must still list invoice lines even when the payload
    # omits line_items under the default 2-number rule.
    assert "bản xem xác nhận vẫn phải liệt kê các dòng hóa đơn đọc được" in body


def test_no_module_rule_tells_the_model_to_skip_write_confirmation():
    for module, rules in module_rules().items():
        assert "KHÔNG hỏi xác nhận" not in rules, module
        assert "KHÔNG cần confirm" not in rules, module
        assert "NO re-prompt" not in rules, module


def test_no_module_shares_a_write_tool():
    """A read tool may serve several modules, a write tool may not."""
    seen: set[str] = set()
    for tools in module_tools().values():
        for tool in tools:
            if tool in READ_ONLY_TOOLS:
                continue
            assert tool not in seen, f"{tool} is exposed by two modules"
            seen.add(tool)


def test_no_keyword_belongs_to_two_modules():
    """Overlapping keywords route the same message to two modules."""
    seen: dict[str, str] = {}
    for module, keywords in MODULE_KEYWORDS.items():
        for keyword in keywords:
            normalized = normalize(keyword)
            if not normalized:
                continue
            assert normalized not in seen or seen[normalized] == module, (
                f"keyword {normalized!r} is claimed by {seen.get(normalized)} and {module}"
            )
            seen[normalized] = module


def test_module_rules_do_not_reference_a_foreign_write_tool():
    """A skill may only tell the model to call tools the module exposes."""
    tools_by_module = module_tools()
    for module, rules in module_rules().items():
        own = set(tools_by_module.get(module, ()))
        for other, other_tools in tools_by_module.items():
            if other == module:
                continue
            for tool in other_tools:
                if tool in READ_ONLY_TOOLS or tool in own:
                    continue
                assert tool not in rules, f"{module} rules mention foreign write tool {tool}"


def test_dry_run_and_single_transfer_qr_are_read_only():
    """Validation and QR payload generation do not mutate state."""
    assert "validate_cash_out" in READ_ONLY_TOOLS
    assert "generate_bank_transfer_qr" in READ_ONLY_TOOLS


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


@pytest.mark.parametrize(
    ("preview", "confirmation", "expected_module", "expected_tool"),
    [
        ("tạo bill 400k chia cho Alice, Bob, Charlie", "xác nhận", "module-expense", "create_expense"),
        ("tạo bill 400k chia cho Alice, Bob, Charlie", "ok xác nhận", "module-expense", "create_expense"),
        ("thêm thành viên EVA", "xác nhận", "module-member", "add_member"),
        ("thêm thành viên EVA", "đồng ý", "module-member", "add_member"),
        ("tất toán tất cả", "xác nhận", "module-debt", "confirm_settlement"),
    ],
)
def test_a_bare_confirmation_keeps_the_prior_module(
    preview, confirmation, expected_module, expected_tool
):
    session = f"pytest-bare-confirm-{expected_module}-{confirmation}"

    route_for_session(session, preview)
    reply = route_for_session(session, confirmation)

    assert reply.module == expected_module
    assert reply.confidence == "continued"
    assert expected_tool in reply.tools


def test_a_confirmation_naming_a_module_action_routes_to_that_module():
    """'xác nhận' is a confirmation verb, not a debt-only intent."""
    assert route_message("xác nhận tạo expense").module == "module-expense"
    assert route_message("xác nhận đóng expense").module == "module-expense"
    assert route_message("xác nhận tạm dừng recurring").module == "module-recurring"
    assert route_message("xác nhận batch").module == "module-debt"
    assert route_message("xác nhận settlement").module == "module-debt"
    assert route_message("huỷ batch settlement pending gần nhất").module == "module-debt"


@pytest.mark.parametrize(
    ("preview", "confirmation", "expected_module", "expected_tool"),
    [
        ("tạo bill 400k chia cho Alice, Bob, Charlie", "xác nhận tạo expense", "module-expense", "create_expense"),
        ("thêm thành viên EVA", "xác nhận thêm EVA", "module-member", "add_member"),
        ("đặt lịch mỗi tuần lúc 19:00", "xác nhận tạm dừng", "module-recurring", "toggle_recurring"),
    ],
)
def test_an_action_naming_confirmation_keeps_the_preview_module(
    preview, confirmation, expected_module, expected_tool
):
    session = f"pytest-action-confirm-{expected_module}-{confirmation}"

    route_for_session(session, preview)
    reply = route_for_session(session, confirmation)

    assert reply.module == expected_module
    assert expected_tool in reply.tools


@pytest.mark.parametrize("confirmation", ["xác nhận batch", "ok xác nhận batch đó"])
def test_an_explicit_batch_confirmation_still_routes_to_debt(confirmation):
    session = f"pytest-explicit-batch-{confirmation}"

    route_for_session(session, "tạo bill 400k chia cho Alice, Bob, Charlie")
    reply = route_for_session(session, confirmation)

    assert reply.module == "module-debt"
    assert "confirm_settlement" in reply.tools


def test_continuation_is_per_session():
    route_for_session("pytest-session-a", "", has_images=True)

    other = route_for_session("pytest-session-b", "Tổng là 630.000đ")

    assert other.module is None


def test_a_keyword_still_beats_the_continuation():
    session = "pytest-keyword-beats"

    route_for_session(session, "", has_images=True)
    route = route_for_session(session, "tạo event cầu lông tối nay")

    assert route.module == "module-event"


# --- Multi-module questions -------------------------------------------------
# Measured on the arch_eval run: every "partial" was a question naming two
# modules, and the single-module route exposed tools for only one of them.

@pytest.mark.parametrize(
    "message",
    [
        "Sự kiện sắp tới và ai đang nợ nhóm?",
        "Tôi nợ ai nhiều nhất, và khoản chi gần nhất gồm những gì?",
        "xem công nợ của nhóm",
        "Thành viên nào đang âm quỹ",
    ],
)
def test_a_question_is_recognised(message: str):
    from courtpay_agents.agent.routing import is_question

    assert is_question(message) is True


@pytest.mark.parametrize(
    "message",
    ["tạo bill 400k chia cho Alice, Bob, Charlie", "đóng expense cầu sân tối qua đi"],
)
def test_an_instruction_is_not_a_question(message: str):
    from courtpay_agents.agent.routing import is_question

    assert is_question(message) is False


def test_a_multi_module_question_exposes_both_modules_read_tools():
    route = route_message("Số dư của Bùi Văn Nam và những khoản Bùi Văn Nam đang nợ?")

    assert route.confidence == "multi"
    assert route.module == "module-member"
    assert {"get_balance", "get_pairwise_debts"} <= set(route.tools)


def test_a_question_exposes_only_read_tools():
    route = route_message("Tôi nợ ai nhiều nhất, và khoản chi gần nhất gồm những gì?")

    assert route.module == "module-debt"
    assert {"get_pairwise_debts", "list_expenses"} <= set(route.tools)
    # A question is lookup-only, including the leading module: no write
    # tools leak into the turn's surface.
    assert not {"create_expense", "close_expense", "settle_all_debts"} & set(
        route.tools
    )


def test_a_question_about_recurring_matches_the_module():
    route = route_message("Sự kiện sắp tới và các khoản định kỳ đang bật?")

    assert "list_recurring" in route.tools


@pytest.mark.parametrize(
    ("message", "tool"),
    [
        ("Thông báo mới và tổng quan tài chính của nhóm?", "list_notifications"),
        ("Công nợ nhóm và hoạt động gần đây?", "get_activity_log"),
        ("Ghi chú của khoản chi gần nhất?", "list_notes"),
    ],
)
def test_a_cross_cut_read_tool_is_exposed_when_named(message: str, tool: str):
    assert tool in route_message(message).tools


def test_a_cross_cut_tool_never_appears_in_a_write_route():
    route = route_message("tạo bill 400k chia cho Alice, Bob, Charlie")

    assert route.confidence == "high"
    assert "list_notifications" not in route.tools
    assert "get_pairwise_debts" not in route.tools


def test_an_instruction_keeps_the_narrow_single_module_route():
    route = route_message("chuyển event vừa tạo thành expense")

    assert route.module == "module-event"
    assert route.confidence == "high"
    assert "create_expense" not in route.tools


def test_the_discovery_fallback_still_answers_a_named_cross_cut_question():
    route = route_message("có thông báo nào mới không")

    assert route.module is None
    assert "list_notifications" in route.tools
    assert set(route.tools) <= set(READ_ONLY_TOOLS)


def test_a_multi_module_question_carries_the_answer_every_part_rule():
    from courtpay_agents.agent.routing import MULTI_TOPIC_RULE

    multi = route_message("Sự kiện sắp tới và ai đang nợ nhóm?")
    single = route_message("Liệt kê các thành viên trong nhóm.")

    assert MULTI_TOPIC_RULE in multi.rules
    assert MULTI_TOPIC_RULE not in single.rules


@pytest.mark.parametrize(
    ("message", "tool"),
    [
        ("tạo bill 400k chia cho Alice, Bob, Charlie", "create_expense"),
        ("đặt lịch mỗi tuần lúc 19:00", "create_recurring"),
        ("tạo event badminton tối thứ 7 lúc 19:00", "create_event"),
    ],
)
def test_a_module_route_keeps_its_own_write_tools(message: str, tool: str):
    assert tool in route_message(message).tools


def test_a_read_question_about_a_write_module_exposes_only_reads():
    route = route_message("Có bao nhiêu khoản chi booking tháng này?")

    assert route.module == "module-expense"
    assert "list_expenses" in route.tools
    assert "create_expense" not in route.tools
    assert set(route.tools) <= set(READ_ONLY_TOOLS)


def test_the_turn_tool_list_is_a_search_over_every_module():
    """Four topics in one question get four modules' read tools.

    The old route stopped at the leading module plus two extras, so the
    fourth topic's tools were never exposed and the answer had to skip it.
    """
    route = route_message(
        "Thành viên nhóm, công nợ, khoản chi gần nhất và sự kiện sắp tới?"
    )

    assert route.confidence == "multi"
    assert {"list_members", "get_pairwise_debts", "list_expenses", "list_events"} <= set(
        route.tools
    )


def test_the_turn_tool_list_never_exceeds_the_cap():
    from courtpay_agents.agent.routing import MAX_TURN_TOOLS

    for message in (
        "Thành viên nhóm, công nợ, khoản chi gần nhất và sự kiện sắp tới?",
        "tổng hợp mọi thứ: thành viên, nợ, chi, event, định kỳ, báo cáo?",
        "tạo bill 400k chia cho Alice, Bob, Charlie",
    ):
        assert len(route_message(message).tools) <= MAX_TURN_TOOLS


def test_a_read_tool_listed_by_two_modules_keeps_both_hint_sets():
    """``get_pairwise_debts`` is listed by debt and reporting.

    Building the index by overwrite made the later module hide the debt
    keywords, so a plain "nợ" question could not find the tool.
    """
    # Member leads the message, so the debt read tool must come from the
    # search rather than from the leading module's own list.
    route = route_message("Thành viên nhóm và ai đang nợ ai bao nhiêu?")

    assert route.module == "module-member"
    assert "get_pairwise_debts" in route.tools
    assert route.confidence == "multi"


def test_the_index_carries_mcp_descriptions_not_just_keywords():
    from courtpay_agents.agent.routing import tool_index

    hints = tool_index()["get_monthly_report"][1]

    assert {"chronological", "breakdown"} <= set(hints)


def test_a_description_phrase_finds_a_tool_no_keyword_names():
    """"Chronological breakdown" is the docstring's own vocabulary.

    No module keyword or tool-name word contains it: the match has to come
    from the MCP description snapshot, which is what makes the turn's list a
    search over the tools the model actually sees.
    """
    route = route_message("Sự kiện sắp tới và chronological breakdown?")

    assert route.confidence == "multi"
    assert "get_monthly_report" in route.tools


def test_every_indexed_tool_has_a_description_in_the_snapshot():
    """A tool added to a skill without regenerating the snapshot loses search.

    The snapshot is the only place the router can learn a tool's own words,
    so drift has to fail here instead of silently narrowing the index.
    """
    from courtpay_agents.agent.routing import tool_index
    from courtpay_agents.agent.tools.tool_catalog import tool_descriptions

    missing = set(tool_index()) - set(tool_descriptions())

    assert not missing, (
        f"no description for {sorted(missing)}; regenerate with "
        "python -m courtpay_agents.agent.tools.tool_catalog"
    )


def test_description_search_can_be_switched_off_for_an_eval_control(monkeypatch):
    """The control arm of a router eval: same code, no description words."""
    from courtpay_agents.agent.routing import tool_index

    tool_index.cache_clear()
    try:
        monkeypatch.setenv("COURTPAY_ROUTER_DESCRIPTIONS", "off")
        hints = tool_index()["get_monthly_report"][1]
        assert "chronological" not in set(hints)
    finally:
        monkeypatch.delenv("COURTPAY_ROUTER_DESCRIPTIONS", raising=False)
        tool_index.cache_clear()


def test_a_write_request_phrased_as_a_question_keeps_its_write_tools():
    route = route_message("Tạo hóa đơn 400k chia đều cho Alice và Bob được không?")

    assert route.module == "module-expense"
    assert "create_expense" in route.tools


def test_write_confirmation_parser_rejects_negation_and_questions():
    from courtpay_agents.agent.routing import is_write_confirmation

    assert is_write_confirmation("ok xác nhận") is True
    assert is_write_confirmation("ok, xác nhận") is True
    assert is_write_confirmation("có") is True
    assert is_write_confirmation("co") is True
    assert is_write_confirmation("có nha") is True
    assert is_write_confirmation("có chứ") is True
    assert is_write_confirmation("oke") is True
    assert is_write_confirmation("đc") is True
    assert is_write_confirmation("tôi có câu hỏi khác") is False
    assert is_write_confirmation("xác nhận tạo expense") is True
    assert is_write_confirmation("tôi đồng ý") is True
    assert is_write_confirmation("tôi xác nhận") is True
    assert is_write_confirmation("tạo đi") is True
    assert is_write_confirmation("thêm đi") is True
    assert is_write_confirmation("đóng luôn") is True
    assert is_write_confirmation("xong") is True
    assert is_write_confirmation("đã chuyển rồi") is True
    assert is_write_confirmation("không đồng ý") is False
    assert is_write_confirmation("ok, không!") is False
    assert is_write_confirmation("đừng tạo") is False
    assert is_write_confirmation("dừng") is False
    assert is_write_confirmation("dừng lại") is False
    assert is_write_confirmation("chưa") is False
    assert is_write_confirmation("từ chối") is False
    assert is_write_confirmation("hủy đi") is False
    assert is_write_confirmation("xác nhận?") is False


def test_write_preview_recognizes_documented_questions():
    from courtpay_agents.agent.routing import is_write_preview

    assert is_write_preview("Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?")
    assert is_write_preview("Bạn muốn thêm Eve với SĐT 0901112222?")
    assert is_write_preview("Có 3 khoản chưa xác nhận thanh toán. Bạn muốn xem khoản nào?") is False
