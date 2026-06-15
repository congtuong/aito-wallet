"""Tests for image-based cash-out skill instructions.

Image intake is now part of the unified `cashout-pipeline` skill (sub-workflow A).
These checks verify the merged skill still enforces the same quality contract:
  - skill file exists and is loadable
  - contract sections for the agent are present
  - required flow tokens (validate, create, caption, close) are referenced
  - discount / final-payable / subtotal precedence is documented
"""
from pathlib import Path

from app.agent.prompts import SYSTEM_PROMPT


# Image intake lives in cashout-pipeline as sub-workflow A.
SKILL_PATH = Path(__file__).resolve().parents[1] / "app" / "agent" / "skills" / "cashout-pipeline" / "SKILL.md"


def test_image_cashout_skill_file_exists() -> None:
    """Image cash-out skill file (now under cashout-pipeline) should exist."""
    assert SKILL_PATH.exists()


def test_image_cashout_skill_has_expected_contract_sections() -> None:
    """Image cash-out skill should expose consistent contract sections."""
    content = SKILL_PATH.read_text(encoding="utf-8")

    # Sub-workflow A is the image intake flow.
    assert "## Sub-workflow A" in content
    # Response style is still governed.
    assert "## Phong cách phản hồi" in content
    # Hard rules gate every action.
    assert "## Quy tắc cứng" in content
    # The conductor handoff section is still required.
    assert "## Bàn giao về conductor" in content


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
    # No long, brittle literal examples that block edits.
    assert "46 tools" not in prompt
    assert "image-cashout-intake" not in prompt
    # Mandatory safety rails.
    assert "không yêu cầu hoặc hiển thị tenant id" in prompt
    assert "không tự động gọi `close_expense`" in prompt
    # Recovery-first policy.
    assert "không được báo lỗi ngay" in prompt
    assert "tối đa 5 lần khôi phục" in prompt
    assert "tuyệt đối không lặp lại" in prompt
    # New: pending_action is auto-managed by the system, not by a tool call.
    assert "hệ thống tự động lưu" in prompt.lower()
    # task_plan is still referenced as the planning primitive.
    assert "task_plan" in prompt


def test_image_cashout_skill_prefers_final_payable_amount_after_discount() -> None:
    """Receipt intake should prefer the final payable amount over subtotal when discounts exist."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()

    assert "phải trả" in content or "final payable" in content
    assert "discount" in content or "giảm giá" in content
    assert "subtotal" in content or "tạm tính" in content
    # And the multi-line rule: never collapse into one line.
    assert "multi-line" in content or "create_multi_line_expense" in content
