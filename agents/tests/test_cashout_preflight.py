"""Tests for cash-out tool pre-flight guard in intercept_tool_result.

The skill rule 'user's final amount is the source of truth' is the canonical
fix; this guard is the LLM-proof safety net that fails fast on malformed args.
"""

from courtpay_agents.agent.execution.interceptor import _pre_check_cash_out_args


# ── create_expense ──────────────────────────────────────────────────────────


def test_create_expense_accepts_positive_int():
    assert _pre_check_cash_out_args("create_expense", {"total_amount": 500_000}) is None


def test_create_expense_rejects_zero():
    err = _pre_check_cash_out_args("create_expense", {"total_amount": 0})
    assert err is not None
    assert err["success"] is False
    assert "total_amount" in err["message"]


def test_create_expense_rejects_negative():
    err = _pre_check_cash_out_args("create_expense", {"total_amount": -100})
    assert err is not None
    assert err["success"] is False


def test_create_expense_rejects_string():
    err = _pre_check_cash_out_args("create_expense", {"total_amount": "500000"})
    assert err is not None
    assert err["success"] is False


def test_create_expense_rejects_float():
    # VND is integer only — float amounts are precision bugs waiting to happen.
    err = _pre_check_cash_out_args("create_expense", {"total_amount": 500_000.5})
    assert err is not None
    assert err["success"] is False


def test_create_expense_rejects_bool():
    # bool is a subclass of int in Python — guard must reject True/False.
    err = _pre_check_cash_out_args("create_expense", {"total_amount": True})
    assert err is not None
    assert err["success"] is False


# ── create_multi_line_expense ──────────────────────────────────────────────


def test_multi_line_accepts_well_formed_items():
    args = {
        "line_items": [
            {"description": "san", "quantity": 1, "unit_price": 200_000},
            {"description": "nuoc", "quantity": 4, "unit_price": 25_000},
        ]
    }
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_rejects_empty_list():
    err = _pre_check_cash_out_args("create_multi_line_expense", {"line_items": []})
    assert err is not None
    assert err["success"] is False
    assert "rỗng" in err["message"].lower() or "empty" in err["message"].lower()


def test_multi_line_rejects_non_list():
    err = _pre_check_cash_out_args(
        "create_multi_line_expense", {"line_items": "not a list"}
    )
    assert err is not None
    assert err["success"] is False


def test_multi_line_rejects_missing_description():
    args = {
        "line_items": [
            {"description": "", "quantity": 1, "unit_price": 100_000},
        ]
    }
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "description" in err["message"]


def test_multi_line_rejects_zero_unit_price():
    args = {
        "line_items": [
            {"description": "free", "quantity": 1, "unit_price": 0},
        ]
    }
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "unit_price" in err["message"]


def test_multi_line_rejects_negative_quantity():
    args = {
        "line_items": [
            {"description": "x", "quantity": -1, "unit_price": 100_000},
        ]
    }
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "quantity" in err["message"]


def test_multi_line_rejects_non_int_unit_price():
    args = {
        "line_items": [
            {"description": "x", "quantity": 1, "unit_price": "100000"},
        ]
    }
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "unit_price" in err["message"]


def test_multi_line_rejects_non_dict_item():
    args = {"line_items": ["not a dict"]}
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "dict" in err["message"].lower()


# ── unrelated tools pass through ───────────────────────────────────────────


def test_other_tools_are_unaffected():
    assert _pre_check_cash_out_args("list_members", {}) is None
    assert _pre_check_cash_out_args("settle_all_debts", {"to_member_id": "x"}) is None
    assert _pre_check_cash_out_args("get_balance", {"member_id": "x"}) is None


def test_multi_line_accepts_fractional_quantity():
    args = {
        "line_items": [
            {"description": "shuttles", "quantity": 1.5, "unit_price": 10_000},
            {"description": "half", "quantity": 0.5, "unit_price": 3},
        ]
    }
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_fractional_total_rounds_half_up():
    from courtpay_agents.agent.execution.interceptor import _sum_line_items

    total, error = _sum_line_items(
        [
            {"description": "a", "quantity": 1.005, "unit_price": 100},
            {"description": "b", "quantity": 1.5, "unit_price": 10_000},
        ]
    )
    assert error is None
    assert total == 15_101


def test_multi_line_rejects_more_than_three_decimals():
    args = {
        "line_items": [
            {"description": "x", "quantity": 1.2345, "unit_price": 100},
        ]
    }
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert err["success"] is False
    assert "3 chữ số thập phân" in err["message"]
