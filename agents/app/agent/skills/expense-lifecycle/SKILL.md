---
name: expense-lifecycle
description: View, update, close, cancel, and delete existing expenses after creation.
---

# Expense Lifecycle Management Skill

Use this skill when the user wants to manage expenses that have already been created.

## When to Use
- "Xem chi tiết khoản chi hôm qua"
- "Sửa tên khoản chi"
- "Đóng khoản chi này đi" (finalize → update balances)
- "Hủy khoản chi" (reverse a closed expense)
- "Xóa khoản chi" (delete an open one)
- "Đổi người trả tiền"

## Expense States
```
open → closed → cancelled
open → deleted
```
- **open**: Can edit, change payer, close, or delete. Balances NOT yet affected.
- **closed**: Settlement transfers created. Balances updated. Can be cancelled (reverses all).
- **cancelled**: All settlement transfers reversed. Final state.

## Flows

### View Expense Detail
```
get_expense_detail(cash_out_id="<UUID>")
```
Returns title, category, total, status, line items, and participant shares.

### List All Expenses
```
list_expenses()                                                # all
list_expenses(status="open")                                   # open only
list_expenses(category="booking")                              # filter by category
list_expenses(title_search="sân")                              # search by title
list_expenses(paid_by_name="Alice")                            # filter by payer
list_expenses(status="open", category="booking")               # combine filters
```

### Update Open Expense (title, category, notes)
```
update_expense(
    cash_out_id="<UUID>",
    title="New title",            # optional
    category="booking",           # optional: booking | ministop | coaching | equipment | other
    notes="Updated notes"         # optional
)
```

### Change Who Paid (open expenses only)
```
update_expense_payer(
    cash_out_id="<UUID>",
    new_paid_by_name="Bob"
)
```

### Close Expense → Create Settlement Transfers
This is the CRITICAL step that makes balances change.
```
close_expense(cash_out_id="<UUID>")
```
Side effects:
- Status → "closed"
- Creates PENDING transfer from each participant to the payer
- Recalculates balances for all affected members

### Cancel Closed Expense → Reverse Everything
```
cancel_expense(cash_out_id="<UUID>")
```
Rules:
- Only works on CLOSED expenses
- Cancels ALL pending settlement transfers
- Cannot cancel if any settlement transfer is already completed
- Recalculates balances

### Delete Open Expense
```
delete_expense(cash_out_id="<UUID>")
```
Rules:
- Only works on OPEN expenses
- Permanently removes the expense

## Response Style
- Keep confirmations short, clear, and explicit.
- Preserve the cautious management tone, but avoid long warnings.

## Process
1. **Always check status first**: Call `get_expense_detail` or `list_expenses` to understand current state.
2. **Explain side effects & ALWAYS CONFIRM before closing**: Since closing a cash-out changes member balances and creates pending settlement transfers, you **MUST ALWAYS** ask the user for explicit confirmation (e.g., "Bạn có chắc chắn muốn chốt khoản chi '[Tên]' trị giá [Số tiền] VND này không?") before calling `close_expense`. Never call it silently or automatically.
   - Nếu lượt hiện tại đã là câu trả lời đồng ý cho xác nhận chốt đang chờ, hãy gọi `close_expense` ngay trong lượt này. Không hỏi lại cùng một xác nhận.
3. **Confirm before destructive actions**: Always ask before cancel/delete.
4. **After closing**: Show settlement summary and remind user to use `debt-settlement` skill to settle payments.
