"""Code-enforced task planner: generates structured TaskPlan from user intent.

Uses the agent's own model via a temporary planning agent so the plan
quality matches the deployment model, without mutating the original
agent's session state or history.
"""

import logging
from typing import Any

from agno.agent import Agent

from courtpay_agents.agent.execution.types import TaskPlan

logger = logging.getLogger(__name__)

# Common CourtPay tools the planner can reference.
# This list is a hint; the planner may include tools not in this list
# if the model knows about them from its training.
KNOWN_TOOLS = [
    # Members
    "list_members", "add_member", "update_member", "remove_member", "get_balance",
    # Reporting
    "get_summary", "get_monthly_report", "get_activity_log",
    "get_my_debts_by_creditor", "get_debts_owed_to_me",
    "get_open_transfers_by_status", "get_pairwise_debts",
    # Cash-out
    "create_expense", "create_multi_line_expense", "validate_cash_out",
    "list_expenses", "get_expense_detail", "update_expense",
    "update_expense_payer", "close_expense", "cancel_expense", "delete_expense",
    "reopen_expense",
    # Recurring
    "list_recurring", "create_recurring", "update_recurring",
    "toggle_recurring", "delete_recurring", "execute_recurring",
    # Settlement + transfers
    "settle_all_debts", "settle_all_debts_from_debtor",
    "bulk_create_net_settlements", "list_settlements",
    "confirm_settlement", "cancel_settlement",
    "list_transfers", "create_transfer", "update_transfer", "delete_transfer",
    # Payment + QR
    "generate_bank_transfer_qr", "request_payment_review",
    "approve_payment_review", "reject_payment_review",
    # Bank config
    "list_bank_configs", "get_bank_config",
]

PLANNING_SYSTEM_PROMPT = """Bạn là Task Planner cho CourtPay.

NHIỆM VỤ:
Phân tích yêu cầu ngườii dùng và tạo kế hoạch thực hiện chi tiết dưới dạng danh sách các bước (task).

QUY TẮC:
1. Mỗi task phải có `description` bằng tiếng Việt, ngắn gọn, rõ ràng.
2. `expected_tools` là danh sách tool names (tiếng Anh) có thể dùng cho task đó.
3. Task đầu tiên thường là thu thập dữ liệu (list, get).
4. Task cuối cùng thường là xác nhận kết quả hoặc mutation (create, update, close).
5. Không tạo quá 7 task cho một yêu cầu đơn giản.
6. Nếu yêu cầu chỉ là tra cứu đơn giản, 1-2 task là đủ.
7. Nếu yêu cầu phức tạp (tạo khoản chi, chốt, thanh toán), tách rõ từng bước.

VÍ DỤ:
Yêu cầu: "Tạo khoản chi cầu lông 500k cho An, Bình, Chi"
Tasks:
1. Liệt kê thành viên để xác định ID của An, Bình, Chi → ["list_members"]
2. Tạo khoản chi cầu lông 500k với các thành viên đã xác định → ["create_expense"]
3. Xác nhận kết quả tạo khoản chi → []
"""


def _planning_input(user_intent: str, tools_hint: list[str]) -> str:
    """The prompt handed to the temporary planning agent."""
    return (
        f"Yêu cầu ngườii dùng: {user_intent}\n\n"
        f"Các tool có sẵn: {', '.join(tools_hint)}\n\n"
        "Tạo kế hoạch thực hiện (TaskPlan) cho yêu cầu này."
    )


def _task_plan_from_result(result: Any) -> TaskPlan | None:
    """The TaskPlan carried by the planning agent result, if valid."""
    if result is None or result.content is None:
        logger.warning("Task planning returned empty result")
        return None

    task_plan = result.content
    if not isinstance(task_plan, TaskPlan):
        logger.warning(f"Task planning returned unexpected type: {type(task_plan)}")
        return None
    return task_plan


def _enrich_task_plan(task_plan: TaskPlan, user_intent: str) -> TaskPlan:
    """Enrich the plan with task IDs and the original intent."""
    # Enrich with IDs and original intent
    task_plan.original_intent = user_intent
    for idx, task in enumerate(task_plan.tasks):
        task.id = f"task-{idx}"
        if task.status not in {"pending", "in_progress", "completed", "failed", "blocked"}:
            task.status = "pending"
    return task_plan


async def generate_task_plan(
    agent: Agent,
    user_intent: str,
    available_tools: list[str] | None = None,
) -> TaskPlan | None:
    """Generate a TaskPlan from user intent using the agent's model.

    Args:
        agent: The original agent (used for its model, not mutated).
        user_intent: The user's request text.
        available_tools: Optional list of available tool names.

    Returns:
        TaskPlan or None if planning failed.
    """
    try:
        tools_hint = available_tools or KNOWN_TOOLS
        planning_input = _planning_input(user_intent, tools_hint)

        # Temporary planning agent: same model, no DB/session side effects
        planning_agent = Agent(
            model=agent.model,
            output_schema=TaskPlan,
            instructions=[PLANNING_SYSTEM_PROMPT],
            debug_mode=False,
        )

        result = await planning_agent.arun(input=planning_input)
        task_plan = _task_plan_from_result(result)
        if task_plan is None:
            return None

        task_plan = _enrich_task_plan(task_plan, user_intent)

        if not task_plan.tasks:
            logger.warning("Task planning produced zero tasks")
            return None

        logger.info(f"Generated task plan with {len(task_plan.tasks)} tasks for intent: {user_intent[:60]}...")
        return task_plan

    except Exception as e:
        logger.error(f"Task planning failed: {e}", exc_info=True)
        return None


def should_generate_task_plan(execution_state: Any) -> bool:
    """Check whether a new task plan should be generated.

    Generates when there is no active task plan or the existing one is complete.
    """
    from courtpay_agents.agent.execution.types import ExecutionState

    if not isinstance(execution_state, ExecutionState):
        return True

    if execution_state.task_plan is None:
        return True

    if execution_state.task_plan.is_complete:
        return True

    return False


TASK_STATUS_ICONS = {
    "pending": "⏳",
    "in_progress": "🔄",
    "completed": "✅",
    "failed": "❌",
    "blocked": "🚫",
}


def _format_task_lines(task_plan: TaskPlan) -> list[str]:
    """One line per planned task."""
    lines: list[str] = []
    for idx, task in enumerate(task_plan.tasks):
        marker = "▶" if idx == task_plan.current_task_index else " "
        status_icon = TASK_STATUS_ICONS.get(task.status, "⏳")
        lines.append(f"{marker} {status_icon} {idx + 1}. {task.description}")
    return lines


def _current_task_lines(task_plan: TaskPlan) -> list[str]:
    """The lines describing the current task, if any."""
    current = task_plan.current_task
    if current is None:
        return []

    lines = ["", f"NHIỆM VỤ HIỆN TẠI: {current.description}"]
    if current.expected_tools:
        lines.append(f"Tool gợi ý: {', '.join(current.expected_tools)}")
    lines.append("→ Thực hiện NHIỆM VỤ HIỆN TẠI này. Không chuyển sang nhiệm vụ tiếp theo cho đến khi hoàn thành.")
    return lines


def get_current_task_hint(task_plan: TaskPlan | None) -> str:
    """Build a Vietnamese hint string for the current active task."""
    if task_plan is None or not task_plan.tasks:
        return ""

    lines = ["KẾ HOẠCH THỰC HIỆN:"]
    lines.extend(_format_task_lines(task_plan))
    lines.extend(_current_task_lines(task_plan))

    return "\n".join(lines)
