"""Tests for _response helpers (TDD - RED phase)."""

from courtpay_mcp.tools._response import ok, fail


def test_ok_returns_success_envelope():
    result = ok("Created expense", {"cash_out_id": "abc-123", "total_amount": 500000})

    assert result["success"] is True
    assert result["message"] == "Created expense"
    assert result["data"]["cash_out_id"] == "abc-123"
    assert result["data"]["total_amount"] == 500000


def test_ok_with_no_data():
    result = ok("Done")

    assert result["success"] is True
    assert result["message"] == "Done"
    assert result["data"] is None


def test_fail_returns_error_envelope():
    result = fail("Member not found")

    assert result["success"] is False
    assert result["message"] == "Member not found"
    assert result["data"] is None


def test_ok_data_can_be_list():
    members = [{"id": "1", "name": "Alice"}, {"id": "2", "name": "Bob"}]
    result = ok("Members listed", {"members": members})

    assert result["success"] is True
    assert len(result["data"]["members"]) == 2
    assert result["data"]["members"][0]["name"] == "Alice"


def test_envelope_is_json_serializable():
    """Result must be serializable by FastMCP."""
    import json

    result = ok("Test", {"id": "abc", "amount": 500000})
    serialized = json.dumps(result)
    parsed = json.loads(serialized)

    assert parsed["success"] is True
    assert parsed["data"]["id"] == "abc"
