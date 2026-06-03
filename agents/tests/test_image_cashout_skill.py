"""Tests for image-based cash-out skill instructions."""

from pathlib import Path

from app.agent.prompts import SYSTEM_PROMPT


SKILL_PATH = Path(__file__).resolve().parents[1] / "app" / "agent" / "skills" / "image-cashout-intake" / "SKILL.md"


def test_image_cashout_skill_file_exists() -> None:
    """Image cash-out skill file should exist."""
    assert SKILL_PATH.exists()


def test_image_cashout_skill_has_expected_contract_sections() -> None:
    """Image cash-out skill should expose consistent contract sections."""
    content = SKILL_PATH.read_text(encoding="utf-8")

    assert "## Ví dụ kích hoạt" in content
    assert "## Luồng bắt buộc" in content
    assert "## Phong cách phản hồi" in content
    assert "## Quy tắc an toàn" in content


def test_image_cashout_skill_includes_required_flow() -> None:
    """Skill should enforce extraction, validation, clarification, and close reminder."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()

    assert "validate_cash_out" in content
    assert "create_expense" in content or "create_multi_line_expense" in content
    assert "caption" in content
    assert "participant_names" in content
    assert "close_expense" in content


def test_system_prompt_keeps_only_stable_policy_rules() -> None:
    """System prompt should keep universal policy, not skill-specific workflow detail."""
    prompt = SYSTEM_PROMPT.lower()

    assert "trợ lý courtpay" in prompt
    assert "tiếng việt" in prompt
    assert "update_session_state" in SYSTEM_PROMPT
    assert '"pending_action": null' in SYSTEM_PROMPT
    assert "không yêu cầu hoặc hiển thị tenant id" in prompt
    assert "không tự động gọi `close_expense`" in SYSTEM_PROMPT
    assert "luôn gọi skill `brainstorm-cases` trước" in prompt
    assert "46 tools" not in prompt
    assert "image-cashout-intake" not in SYSTEM_PROMPT


def test_image_cashout_skill_prefers_final_payable_amount_after_discount() -> None:
    """Receipt intake should prefer the final payable amount over subtotal when discounts exist."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()

    assert "final payable" in content or "phải trả" in content
    assert "discount" in content or "giảm giá" in content
    assert "subtotal" in content or "tạm tính" in content
