---
name: brainstorm-cases
description: Analyze complex or ambiguous group finance scenarios and create a validation-first execution plan.
---

# Brainstorm & Plan Skill

Use this skill when the user provides complex, multi-faceted financial information that doesn't fit a standard template.

## When to Use
- User describes multiple interlinked transactions (e.g., "Alice paid for X, Bob paid for Y, we need to settle Z").
- User provides a narrative instead of a simple expense statement.
- Intent involves multiple tool calls across different categories.
- User wants to set up recurring expenses.
- User wants to review group financial status.

## Process

### 1. Analyze
Identify all actors, amounts, categories, and relationships.

### 2. Map to Tool Calls
Map the narrative to MCP tool sequences:

| Intent | Tool Sequence |
|--------|--------------|
| Group cost shared | `validate_cash_out` → `create_expense` → ask for separate close confirmation |
| Peer settlement | Prefer `get_debt_pairs()` → `settle_all_debts()` → `send_bank_qr` → `confirm_settlement` for multiple pending transfers to the same recipient; use individual transfer QR only for one specific transfer |
| Missing members | `list_members` → `add_member` (with confirmation) |
| Recurring setup | `create_recurring` |
| Check balances | `list_members` / `get_balance` / `get_debts` |
| Generate QR | `list_bank_configs` → `generate_bank_transfer_qr` |
| Review expense | `get_expense_detail` |
| Cancel expense | `cancel_expense` |
| View reports | `get_summary` / `get_monthly_report` / `get_debts` |
| Activity history | `get_activity_log` |
| Add discussion | `add_note` |

### 3. Draft Plan
Create a very short plan summary.
Example: "Tôi sẽ tạo 2 khoản chi, thêm 1 thành viên, rồi ghi 1 khoản chuyển tiền."

### 4. Request Approval
"Đúng ý bạn không? Tôi tiến hành nhé?"

### 5. Execute
Only call tools after user confirms ("Có", "Đồng ý", "OK", "Tiếp đi").

## Response Style
- Keep plan summaries very short.
- Default to 1 short paragraph or 2-4 bullets max.
- Keep the skill's planning voice, but avoid long explanations.

## Best Practices
- Never execute multi-step plans without confirmation.
- If info is missing (e.g., a specific total), stop and ask during Brainstorm phase.
- Be transparent about how you split costs.
- Save pending plan in `execution_state` before asking for approval to create members.
