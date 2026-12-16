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


def test_default_skills_dir_points_at_the_current_tree():
    from harness.rules import SKILLS_DIR

    assert SKILLS_DIR == SKILLS
    assert SKILLS_DIR.is_dir()


def test_the_shipped_rules_match_the_shipped_tools():
    """Compile the real MCP signatures offline instead of maintaining a copy."""
    from harness.rules import load_mcp_tool_schemas

    schemas = load_mcp_tool_schemas()

    # Guard the AST extractor against silently reading nothing.
    assert len(schemas) >= 50
    assert "member_identifier" in schemas["update_member"]
    assert "created_by_name" in schemas["create_recurring"]
    assert {"paid_by_member_id", "category", "split_type"} <= set(
        schemas["event_convert"]
    )

    issues = check_rules(schemas, SKILLS)

    assert issues == [], "\n".join(
        f"{i.skill}:{i.line} {i.detail}" for i in issues
    )
