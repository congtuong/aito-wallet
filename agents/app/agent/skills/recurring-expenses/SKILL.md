---
name: recurring-expenses
description: Create and manage recurring expense templates that can be executed periodically.
---

# Recurring Expenses Skill

Use this skill when the user wants to set up expenses that repeat on a schedule.

## When to Use
- "Tạo khoản chi định kỳ mỗi thứ 2"
- "Thiết lập lịch thuê sân hàng tuần"
- "Khoản chi lặp lại hàng tháng"
- "Tắt/bật khoản chi định kỳ"
- "Chạy khoản chi định kỳ tuần này"

## Recurring States
- **active**: Template is running, can be executed.
- **paused**: Template is paused, cannot be executed until resumed.

## Flows

### List Recurring Templates
```
list_recurring()                                        # all
list_recurring(is_active=true)                          # active only
list_recurring(category="booking")                      # filter by category
list_recurring(title_search="court")                    # search by title
```

### Create Recurring Template
```
create_recurring(
    created_by_name="Alice",
    paid_by_name="Alice",
    title="Weekly court booking",
    category="booking",
    total_amount=200000,
    cron_pattern="weekly:mon",          # schedule pattern
    split_type="equal",                 # default split strategy
    participant_names=["Alice", "Bob", "Charlie"]
)
```

**Cron Patterns**:
- `weekly:mon` through `weekly:sun` — weekly on specific day
- `monthly:1` through `monthly:31` — monthly on specific day

**With line items**:
```
create_recurring(
    ...,
    line_items=[
        {"description": "Court fee", "unit_price": 200000, "quantity": 1},
        {"description": "Shuttlecocks", "unit_price": 50000, "quantity": 2}
    ]
)
```

### Execute (Create Expense from Template)
This creates a NEW open expense from the recurring template.
```
execute_recurring(recurring_id="<UUID>")
```
Note: The created expense is OPEN — must call `close_expense` to update balances.

### Toggle Active/Paused
```
toggle_recurring(recurring_id="<UUID>")
```
Pauses an active template or resumes a paused one.

### Update Template
```
update_recurring(
    recurring_id="<UUID>",
    title="Updated title",              # optional
    total_amount=250000,                # optional
    cron_pattern="weekly:fri"           # optional
)
```

### Delete Template
```
delete_recurring(recurring_id="<UUID>")
```

## Response Style
- Keep schedule confirmations and reminders concise.
- Preserve the planner tone, but avoid long scheduling explanations.

## Process
1. **Always confirm schedule**: Ask user to confirm the cron pattern before creating.
2. **Explain execute flow**: "Khi chạy, tôi sẽ tạo một khoản chi mới dạng OPEN. Bạn cần đóng (close) nó để cập nhật số dư."
3. **Template is not an expense**: Recurring templates do NOT affect balances. Only `execute_recurring` + `close_expense` does.
