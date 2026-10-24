"""Tests for the expense skill's image-cash-out contract.

The legacy `cashout-pipeline/SKILL.md` was folded into `module-expense/SKILL.md`.
These checks verify the unified skill still enforces the contracts that the
image-cash-out flow relies on:
  - validate → create_expense chain is documented
  - multi-line is supported (no silent collapse to one line)
  - close_expense is wired after create
  - the system prompt keeps universal policy, not skill-specific workflow
"""
from pathlib import Path

from courtpay_agents.agent.prompts import SYSTEM_PROMPT


# Image intake lives in module-expense as the unified expense flow.
SKILL_PATH = Path(__file__).resolve().parents[1] / "courtpay_agents" / "agent" / "skills" / "module-expense" / "SKILL.md"


def test_expense_skill_file_exists() -> None:
    """module-expense skill file must exist."""
    assert SKILL_PATH.exists()


def test_expense_skill_has_routing_section() -> None:
    """module-expense must expose routing rules."""
    content = SKILL_PATH.read_text(encoding="utf-8")
    assert "## Routing" in content
    assert "## CHAIN FOLLOW-UP" in content


def test_expense_skill_includes_required_flow() -> None:
    """Skill must enforce validation → create_expense chain + multi-line path."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()

    assert "validate_cash_out" in content
    assert "create_expense" in content
    assert "create_multi_line_expense" in content
    assert "close_expense" in content
    # Image intake is now a routing path, not a dedicated section.
    assert "ảnh hóa đơn" in content or "ảnh" in content


def test_expense_skill_handles_multi_line_bills() -> None:
    """Multi-line bills must not collapse into a single line item."""
    content = SKILL_PATH.read_text(encoding="utf-8").lower()
    assert "multi-line" in content or "multi_line" in content or "nhiều món" in content


def test_system_prompt_owns_no_skill_workflow_detail() -> None:
    """The system prompt is the lean base layer — no module workflow.

    The routing happens in code and the operating rules of the routed
    module are injected from its skill file. The system prompt only
    owns: how to act, the tool-result contract, the recovery policy,
    the answer format and the scope.
    """
    prompt = SYSTEM_PROMPT.lower()

    assert "trợ lý courtpay" in prompt
    assert "tiếng việt" in prompt
    # Acting, not reporting: the assistant has to call the tool.
    assert "gọi tool" in prompt
    assert "tool result" in prompt or "kết quả tool" in prompt
    # Recovery cap is a system-level invariant.
    assert "5 lần" in prompt or "5 luồng" in prompt
    # Skill workflow detail must NOT live in the system prompt.
    assert "46 tools" not in prompt
    assert "image-cashout-intake" not in prompt
    assert "## routing" not in prompt  # module-expense routing section
    # The model is not asked to classify or to write a plan any more.
    assert "phân loại ý định" not in prompt
    assert "task_plan" not in prompt
