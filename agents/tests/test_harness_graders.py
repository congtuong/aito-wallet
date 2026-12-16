"""The graders: what counts as a pass, a fail and a review."""
from __future__ import annotations

from harness.graders import (
    FAIL,
    NEEDS_REVIEW,
    PASS,
    Trial,
    code_grade,
    grade,
    human_grade,
)
from harness.spec import Eval, Turn


def _eval(turn: Turn, **kwargs) -> Eval:
    return Eval(
        id="x",
        description="d",
        model="m",
        turns=[turn],
        **kwargs,
    )


def _trial(tools=(), answers=("done",), durations=(1.0,), errors=(None,), args=None) -> Trial:
    return Trial(
        eval_id="x",
        tools_per_turn=[list(tools)],
        tool_args_per_turn=[list(args or [])],
        answers=list(answers),
        durations=list(durations),
        errors=list(errors),
    )


def test_a_matching_tool_call_passes():
    verdict = code_grade(_eval(Turn(user_msg="hi", must_call=["list_members"])), _trial(["list_members"]))
    assert verdict.status == PASS
    assert verdict.failures == []


def test_a_missing_tool_call_fails():
    verdict = code_grade(
        _eval(Turn(user_msg="hi", must_call=["list_members"])),
        _trial(["get_balance"]),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "missing_tool"
    assert verdict.failures[0].tool == "list_members"


def test_must_call_any_accepts_one_of_the_group():
    turn = Turn(user_msg="hi", must_call_any=["get_pairwise_debts", "get_my_debts_by_creditor"])
    assert code_grade(_eval(turn), _trial(["get_pairwise_debts"])).status == PASS
    assert code_grade(_eval(turn), _trial(["list_members"])).status == FAIL


def test_a_forbidden_tool_fails():
    verdict = code_grade(
        _eval(Turn(user_msg="hi", forbid=["add_member"])),
        _trial(["add_member"]),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "forbidden_tool"


def test_the_answer_has_to_contain_the_expected_text():
    verdict = code_grade(
        _eval(Turn(user_msg="hi", answer_must_contain=["Alice"])),
        _trial(["list_members"], answers=["Có 5 thành viên"]),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "missing_answer"


def test_the_answer_must_not_contain_the_forbidden_text():
    verdict = code_grade(
        _eval(Turn(user_msg="hi", answer_must_not_contain=["đã thêm"])),
        _trial(["add_member"], answers=["Đã thêm Eve vào nhóm"]),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "forbidden_answer"


def test_the_latency_budget_is_checked():
    verdict = code_grade(
        _eval(Turn(user_msg="hi", max_seconds=2.0)),
        _trial(["list_members"], durations=(9.0,)),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "latency_budget"


def test_a_runtime_error_fails_the_turn():
    verdict = code_grade(
        _eval(Turn(user_msg="hi")),
        _trial([], errors=("RUN_ERROR: boom",)),
    )
    assert verdict.status == FAIL
    assert verdict.failures[0].kind == "runtime_error"


def test_the_arguments_of_a_call_are_checked():
    turn = Turn(
        user_msg="hi",
        must_call=["create_expense"],
        must_have_args={"create_expense": {"total_amount": 100000}},
    )
    good = code_grade(
        _eval(turn),
        _trial(["create_expense"], args=[{"__tool__": "create_expense", "total_amount": 100000}]),
    )
    bad = code_grade(
        _eval(turn),
        _trial(["create_expense"], args=[{"__tool__": "create_expense", "total_amount": 1}]),
    )
    assert good.status == PASS
    assert bad.status == FAIL
    assert bad.failures[0].kind == "missing_arg"


def test_the_order_of_the_calls_is_checked():
    turn = Turn(user_msg="hi", must_call=["a_tool", "b_tool"])
    good = code_grade(_eval(turn), _trial(["a_tool", "b_tool"]))
    bad = code_grade(_eval(turn), _trial(["b_tool", "a_tool"]))
    assert good.status == PASS
    assert bad.status == FAIL
    assert bad.failures[0].kind == "wrong_order"


def test_the_human_grader_never_decides():
    verdict = human_grade(_eval(Turn(user_msg="hi")), _trial(["list_members"]))
    assert verdict.status == NEEDS_REVIEW


def test_the_grader_dispatcher_follows_the_eval():
    assert grade(_eval(Turn(user_msg="hi")), _trial(["x"])).status == PASS
    assert grade(_eval(Turn(user_msg="hi"), grader="human"), _trial(["x"])).status == NEEDS_REVIEW
