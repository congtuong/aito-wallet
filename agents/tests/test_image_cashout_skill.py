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

from app.agent.prompts import SYSTEM_PROMPT


# Image intake lives in module-expense as the unified expense flow.
SKILL_PATH = Path(__file__).resolve().parents[1] / "app" / "agent" / "skills" / "module-expense" / "SKILL.md"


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


def test_system_prompt_is_orchestrator_only() -> None:
    """System prompt is the orchestrator layer — no skill workflow detail.

    The skill bodies own routing, chain rules, gotchas. The system prompt
    only owns: classification, intent routing by skill, tool-result handling,
    guardrails, personalization hooks, out-of-scope.
    """
    prompt = SYSTEM_PROMPT.lower()

    assert "trợ lý courtpay" in prompt
    assert "tiếng việt" in prompt
    # Orchestrator owns classification + cross-cutting rules.
    assert "phân loại ý định" in prompt or "phân loại" in prompt
    assert "tool result handling" in prompt or "tool result" in prompt
    # Recovery cap is a system-level invariant.
    assert "5 lần" in prompt or "5 luồng" in prompt
    # Skill workflow detail must NOT live in the system prompt.
    assert "46 tools" not in prompt
    assert "image-cashout-intake" not in prompt
    # Specific skill routing rules belong in skill bodies.
    assert "## routing" not in prompt  # module-expense routing section
    # task_plan is referenced as a planning primitive.
    assert "task_plan" in prompt
