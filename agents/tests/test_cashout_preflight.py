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


# ── participant_slots ──────────────────────────────────────────────────────


def _slot_args(
    slots,
    *,
    split_type: str | None = "equal",
    participants: list[str] | None = None,
) -> dict:
    """One line item carrying slot counts, plus the tool-level participants."""
    item = {
        "description": "sân",
        "quantity": 1,
        "unit_price": 1_100_000,
        "participant_slots": slots,
    }
    if split_type is not None:
        item["split_type"] = split_type
    if participants is not None:
        item["participant_names"] = participants
    return {
        "line_items": [item],
        "participant_names": ["An", "Bình", "Châu", "Dũng"],
    }


def test_multi_line_accepts_slot_payload():
    # 11 slots over 4 people — someone pays double, someone half.
    args = _slot_args({"An": 5, "Bình": 3, "Châu": 2, "Dũng": 1})
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_accepts_slot_keys_as_member_ids():
    first = "11111111-1111-1111-1111-111111111111"
    second = "22222222-2222-2222-2222-222222222222"
    args = _slot_args({first: 2, second: 1}, split_type=None)
    args["participant_ids"] = [first, second]
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_rejects_unknown_slot_participant():
    args = _slot_args({"An": 2, "Ghost": 1})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert err["success"] is False
    assert "participant_slots" in err["message"]
    assert "Ghost" in err["message"]


def test_multi_line_rejects_non_mapping_slots():
    args = _slot_args(["An", 2])
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_non_int_slot_count():
    args = _slot_args({"An": "2", "Bình": 1})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_bool_slot_count():
    # bool is an int subclass — a True slot would silently behave like 1.
    args = _slot_args({"An": True})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_zero_slot_count():
    args = _slot_args({"An": 0, "Bình": 1})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_slot_count_above_limit():
    args = _slot_args({"An": 1_001})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_slot_total_above_limit():
    args = _slot_args({"An": 600, "Bình": 401})
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_slots_on_non_equal_split():
    args = _slot_args({"An": 2}, split_type="custom")
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert err["success"] is False
    assert "participant_slots" in err["message"]


def test_multi_line_rejects_slots_when_tool_split_type_not_equal():
    args = _slot_args({"An": 2}, split_type=None)
    args["split_type"] = "percentage"
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]


def test_multi_line_item_split_type_wins_over_tool_split_type():
    # The line item's own equal split keeps slots valid even when the tool
    # level default is custom.
    args = _slot_args({"An": 2}, split_type="equal")
    args["split_type"] = "custom"
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_accepts_empty_slots_on_non_equal_split():
    # An empty map means "no slots", matching the backend validator.
    args = _slot_args({}, split_type="custom")
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_multi_line_slot_keys_are_scoped_to_the_line_item():
    # Châu is a participant of the expense, but this line item narrowed its
    # participants to An + Bình, so Châu cannot take slots here.
    args = _slot_args({"Châu": 1}, participants=["An", "Bình"])
    err = _pre_check_cash_out_args("create_multi_line_expense", args)
    assert err is not None
    assert "participant_slots" in err["message"]
    assert "Châu" in err["message"]


def test_multi_line_defers_slot_keys_without_participant_list():
    # Without a declared participant list the keys need DB resolution, so the
    # key-set check belongs to the MCP layer.
    args = {
        "line_items": [
            {
                "description": "sân",
                "quantity": 1,
                "unit_price": 100_000,
                "participant_slots": {"An": 2},
            }
        ]
    }
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_slots_by_uuid_accepted_when_line_declares_names():
    import uuid as _uuid

    args = {
        "line_items": [
            {
                "description": "x",
                "quantity": 1,
                "unit_price": 100,
                "participant_names": ["An"],
                "participant_slots": {str(_uuid.uuid4()): 2},
            }
        ]
    }
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None


def test_slots_by_name_accepted_when_line_declares_only_ids():
    import uuid as _uuid

    member_id = str(_uuid.uuid4())
    args = {
        "line_items": [
            {
                "description": "x",
                "quantity": 1,
                "unit_price": 100,
                "participant_ids": [member_id],
                "participant_slots": {"An": 2},
            }
        ]
    }
    assert _pre_check_cash_out_args("create_multi_line_expense", args) is None
