"""The rules check: do the skill files still match the tools?"""
from __future__ import annotations

from pathlib import Path

from harness.rules import check_rules

SKILLS = Path(__file__).resolve().parent.parent / "courtpay_agents" / "agent" / "skills"


def test_a_parameter_the_tool_does_not_have_is_reported():
    # The skill calls list_members(search=...); the tool has no such
    # parameter any more.
    schemas = {"list_members": ()}
    skill = SKILLS / "module-member"
    issues = check_rules(schemas, skill)

    assert any(
        issue.kind == "unknown_parameter" and issue.tool == "list_members"
        for issue in issues
    )


def test_a_tool_the_server_does_not_offer_is_reported():
    issues = check_rules({"list_members": ()}, SKILLS / "module-member")

    assert any(issue.kind == "unknown_tool" for issue in issues)
    assert any(issue.tool == "add_member" for issue in issues)


def test_prose_words_are_not_tool_calls():
    """Only names that look like a tool of this product are reported."""
    issues = check_rules({}, SKILLS / "module-member")

    assert all(issue.tool.startswith(("get_", "list_", "create_", "update_", "delete_")) or
               issue.tool in {"add_member", "remove_member"} for issue in issues)


def test_the_shipped_rules_match_the_shipped_tools():
    """The catalogue below is the one the MCP server offers today."""
    schemas = {
        "list_members": ("search",),
        "add_member": ("name", "phone", "role"),
        "update_member": ("member_id", "name", "phone", "role"),
        "remove_member": ("member_id",),
        "get_balance": ("name",),
        "get_debt_pairs": ("member_id",),
        "get_debts": ("member_id",),
        "get_simplified_debts": (),
        "get_debt_summary": (),
        "list_expenses": ("status", "category", "title_search", "paid_by_name"),
        "get_expense_detail": ("cash_out_id",),
        "create_expense": (
            "created_by_name",
            "paid_by_name",
            "title",
            "category",
            "total_amount",
            "split_type",
            "participant_names",
            "custom_splits",
            "notes",
        ),
        "create_multi_line_expense": (
            "created_by_name",
            "paid_by_name",
            "line_items",
            "split_type",
            "participant_names",
            "category",
            "title",
            "custom_splits",
            "notes",
        ),
        "validate_cash_out": (),
        "update_expense": ("cash_out_id",),
        "update_expense_payer": ("cash_out_id", "paid_by_name"),
        "close_expense": ("cash_out_id",),
        "cancel_expense": ("cash_out_id",),
        "delete_expense": ("cash_out_id",),
        "reopen_expense": ("cash_out_id",),
        "list_events": ("status_filter",),
        "create_event": ("title", "description", "start_time", "end_time", "location"),
        "event_vote": ("event_id",),
        "event_close_voting": ("event_id",),
        "event_convert": ("event_id", "total_amount"),
        "list_notifications": ("unread_only", "type"),
        "mark_notification_read": ("notification_id",),
        "mark_all_notifications_read": (),
        "list_recurring": ("is_active", "category", "title_search"),
        "create_recurring": (
            "title",
            "category",
            "total_amount",
            "cron_pattern",
            "paid_by_name",
            "participant_names",
        ),
        "execute_recurring": ("recurring_id",),
        "toggle_recurring": ("recurring_id",),
        "update_recurring": ("recurring_id",),
        "delete_recurring": ("recurring_id",),
        "get_summary": (),
        "get_monthly_report": (),
        "settle_all_debts": ("to_member_identifier", "bank_config_id"),
        "confirm_settlement": ("batch_id",),
        "cancel_settlement": ("batch_id",),
        "bulk_create_net_settlements": ("scope", "bank_config_id"),
        "list_settlements": ("status",),
        "list_transfers": ("to_name", "from_name", "status"),
        "generate_bank_transfer_qr": ("transfer_id",),
        "request_payment_review": ("payment_id",),
        "approve_payment_review": ("payment_id",),
        "reject_payment_review": ("payment_id",),
    }
    issues = check_rules(schemas, SKILLS)

    assert issues == [], "\n".join(
        f"{i.skill}:{i.line} {i.detail}" for i in issues
    )
