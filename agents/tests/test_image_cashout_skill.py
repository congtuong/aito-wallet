"""Tests for image-based cash-out intake skill instructions."""

from pathlib import Path

from app.agent.prompts import SYSTEM_PROMPT


SKILL_PATH = Path(__file__).resolve().parents[1] / "app" / "agent" / "skills" / "image-cashout-intake" / "SKILL.md"


def test_image_cashout_skill_file_exists() -> None:
    """Image cash-out skill file should exist."""
    assert SKILL_PATH.exists()


def test_image_cashout_skill_includes_required_flow() -> None:
    """Skill should enforce extraction, validation, clarification, and close reminder."""
    content = SKILL_PATH.read_text(encoding="utf-8")

    assert "validate_cash_out" in content
    assert "create_expense" in content or "create_multi_line_expense" in content
    assert "caption" in content.lower()
    assert "thành viên" in content.lower()
    assert "close_expense" in content


def test_system_prompt_routes_image_cashout_requests_to_skill() -> None:
    """System prompt should include routing and guardrails for image cash-out intake."""
    prompt = SYSTEM_PROMPT.lower()

    assert "image-cashout-intake" in SYSTEM_PROMPT
    assert "ảnh" in prompt
    assert "caption" in prompt
    assert "close_expense" in SYSTEM_PROMPT
    assert "phải trả" in prompt or "final payable" in prompt
    assert "subtotal" in prompt or "tạm tính" in prompt
    assert "giảm giá" in prompt or "discount" in prompt


def test_image_cashout_skill_prefers_final_payable_amount_after_discount() -> None:
    """Receipt intake should prefer the final payable amount over subtotal when discounts exist."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()

    assert "final payable" in content or "phải trả" in content
    assert "discount" in content or "giảm giá" in content
    assert "subtotal" in content or "tạm tính" in content
