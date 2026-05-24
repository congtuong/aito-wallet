---
name: expense-recording
description: Validate and record shared cash-outs, including multi-line receipts and granular per-line splits.
---

# Expense Recording Skill

Use this skill for all NEW shared group expenditures and cash-outs.

## 1. Basic Flow (Single-line, Uniform Split)
Use when all items are split among the same people using the same rule.

**Tools**: `validate_cash_out` → `create_expense`

**Step 1 — Validate** (dry-run, no data written):
```
validate_cash_out(
    created_by_name="Alice",
    paid_by_name="Alice",
    category="booking",           # booking | ministop | coaching | equipment | other
    total_amount=200000,          # VND integer
    split_type="equal",           # equal | custom | percentage
    participant_names=["Alice", "Bob", "Charlie"],
    title="Court booking Saturday",
    notes="optional notes"
)
```
Check `ok == true`. If `missing_members` is non-empty → pause and use `member-discovery`.

**Step 2 — Create** (only after validation passes):
```
create_expense(
    created_by_name="Alice",
    paid_by_name="Alice",
    title="Court booking Saturday",
    category="booking",
    total_amount=200000,
    split_type="equal",
    participant_names=["Alice", "Bob", "Charlie"]
)
```
Returns: `{success: true, data: {cash_out_id: "<UUID>", title, category, total_amount, status: "open", paid_by_name, shares: [...]}}`

**DO NOT CLOSE AUTOMATICALLY**:
- The newly created expense is in the `OPEN` state.
- **Stop here** and ask the user to review the details. DO NOT call `close_expense` in the same execution turn.
- Give the user time to inspect or edit the cash-out.
- Only close the expense (`close_expense(cash_out_id=...)`) when the user explicitly requests to "close", "finalize", or "chốt" the expense.

## 2. Advanced Flow (Multi-line, Per-line Splits)
Use when items have different participants or different split rules per line.

```
create_multi_line_expense(
    created_by_name="Alice",
    paid_by_name="Alice",
    line_items=[
        {
            "description": "Court fee",
            "unit_price": 200000,
            "quantity": 1,
            "participant_names": ["Alice", "Bob", "Charlie"],
            "split_type": "equal"
        },
        {
            "description": "Shuttlecocks",
            "unit_price": 50000,
            "quantity": 2,
            "participant_names": ["Alice", "Bob"],
            "split_type": "custom",
            "custom_splits": {"Alice": 30000, "Bob": 70000}
        }
    ],
    split_type="equal",           # default if not overridden per line
    participant_names=["Alice", "Bob", "Charlie"],  # default participants
    category="booking"
)
```

## 3. Custom / Percentage Splits
```
# Custom: amounts must sum to total
create_expense(..., split_type="custom",
    custom_splits={"Alice": 150000, "Bob": 50000})

# Percentage: must sum to 100
create_expense(..., split_type="percentage",
    custom_splits={"Alice": 75, "Bob": 25})
```

## Response Style
- Keep collection questions short and direct.
- Preserve the careful recorder tone, but avoid long summaries after create.

## Processing Rules
- **Name-First**: Use member names as identifiers. Never show UUIDs to users.
- **Validation-First**: ALWAYS call `validate_cash_out` before mutation for complex expenses.
- **Payer Must Be Participant**: The payer must appear in participant_names.
- **Categories**: `booking`, `ministop`, `coaching`, `equipment`, `other`.
- **Close After Create**: Remind the user that the expense is OPEN and needs `close_expense` to update balances.
- **Resume Safely**: If member creation is needed, save draft in `execution_state` and continue after confirmation.
