"""Diagnose why an ExecutionState payload fails validation."""

import sys
from courtpay_agents.agent.execution.types import ExecutionState

# Exact state user showed (from session summary)
PAYLOAD = {
    "pending_action": {
        "type": "correction",
        "reason": "open_expense_needs_update",
        "payload": {
            "cash_out_id": "675d6a74-0e48-4f06-a81c-0ced945e2185",
            "requested_correction": "receipt_total_59k_discount_khoaitay_6k",
        },
        "attempts": 0,
        "max_attempts": 5,
    },
    "task_plan": {
        "tasks": [
            {
                "id": "task-0",
                "description": "Liệt kê thành viên để xác định ID của Trường 1, tường 2, yunyun và kakushi",
                "expected_tools": ["list_members", "get_member"],
                "status": "pending",
                "result_summary": None,
            },
            {
                "id": "task-1",
                "description": "Tạo cash-out cho Trường 1 idomie",
                "expected_tools": ["create_cash_out"],
                "status": "pending",
                "result_summary": None,
            },
            {
                "id": "task-2",
                "description": "Tạo cash-out cho tường 2 idomie",
                "expected_tools": ["create_cash_out"],
                "status": "pending",
                "result_summary": None,
            },
            {
                "id": "task-3",
                "description": "Tạo cash-out cho yunyun dasani + khoai tây cay và kakushi hảo hảo",
                "expected_tools": ["create_cash_out"],
                "status": "pending",
                "result_summary": None,
            },
        ],
        "current_task_index": 0,
        "original_intent": "Trường 1 idomie, tường 2 idomie, yunyun dasani với khoai tây cay, kakushi 1 hảo hảo",
    },
}


def diagnose(payload: dict):
    print("=" * 60)
    print("DIAGNOSING EXECUTION STATE")
    print("=" * 60)
    print(f"\nPayload keys: {list(payload.keys())}")

    try:
        state = ExecutionState.model_validate(payload)
        print("\n✅ VALIDATES SUCCESSFULLY")
        print(f"   pending_action: {state.pending_action}")
        print(f"   task_plan tasks: {len(state.task_plan.tasks) if state.task_plan else 0}")
        return 0
    except Exception as e:
        print("\n❌ VALIDATION FAILED")
        print(f"   Error: {e}")
        return 1


def diagnose_with_bad_task():
    """Reproduce the actual error from logs: tasks.4 = 'current_task_index'."""
    print("\n" + "=" * 60)
    print("TESTING WITH CORRUPTED TASKS ARRAY (from error logs)")
    print("=" * 60)

    bad_payload = {
        "pending_action": {
            "type": "correction",
            "reason": "open_expense_needs_update",
            "payload": {"cash_out_id": "x", "requested_correction": "y"},
            "attempts": 0,
            "max_attempts": 5,
        },
        "task_plan": {
            "tasks": [
                {"id": "task-0", "description": "d0", "expected_tools": [], "status": "pending", "result_summary": None},
                {"id": "task-1", "description": "d1", "expected_tools": [], "status": "pending", "result_summary": None},
                {"id": "task-2", "description": "d2", "expected_tools": [], "status": "pending", "result_summary": None},
                {"id": "task-3", "description": "d3", "expected_tools": [], "status": "pending", "result_summary": None},
                "current_task_index",  # THIS is the corruption from error logs
            ],
            "current_task_index": 0,
            "original_intent": "test",
        },
    }

    try:
        ExecutionState.model_validate(bad_payload)
        print("\n✅ Validated (unexpected)")
        return 0
    except Exception as e:
        print("\n❌ VALIDATION FAILED (expected)")
        print(f"   Error: {e}")
        return 1


if __name__ == "__main__":
    code = diagnose(PAYLOAD)
    code2 = diagnose_with_bad_task()
    sys.exit(code or code2)
