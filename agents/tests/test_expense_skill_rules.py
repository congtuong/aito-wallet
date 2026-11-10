"""Rules the expense skill must carry.

The skill body *is* the model's operating manual for a bill, so a missing
rule is a missing feature: the model cannot invent the multi-slot case.
"""
from __future__ import annotations

from pathlib import Path

SKILL_PATH = (
    Path(__file__).resolve().parents[1]
    / "courtpay_agents"
    / "agent"
    / "skills"
    / "module-expense"
    / "SKILL.md"
)


def test_skill_exposes_the_member_lookup_tool():
    frontmatter = SKILL_PATH.read_text().split("---")[1]

    assert "list_members" in frontmatter


def test_skill_documents_multi_slot_and_guest_rules():
    body = SKILL_PATH.read_text()
    normalized = body.replace("`", "'").replace('"', "'")

    # One person, several shares: custom split, never a repeated name.
    assert "Nhiều slot" in body
    assert "split_type='custom'" in normalized
    assert "trùng tên" in body
    # A friend who is not a member yet.
    assert "chưa là thành viên" in body
