---
name: expense-recording
description: Record group expenses with support for granular per-line participant splits.
---

# Expense Recording Skill

Use this skill for all shared group expenditures.

## 1. Basic Flow (Uniform Split)
Use this when all items in an expense are split among the same people using the same rule.
- **Action**: Call `create_expense` (single item) or `create_multi_line_expense` (multiple items).

## 2. Advanced Flow (Granular Per-Line Splits)
Use this when items in an expense have different participants (e.g., "Food for everyone, but Wine only for Alice and Bob").

### Decomposition Strategy:
If an invoice has items with different split requirements:
1.  **Group Items**: Group line items by their shared participant list.
2.  **Execute Multiple Calls**:
    - Call `create_expense` (or `create_multi_line_expense`) for the **first group** (e.g., Food).
    - Call `create_expense` (or `create_multi_line_expense`) for the **second group** (e.g., Wine).
3.  **Communication**: Explain to the user: "I've recorded this as two separate entries because they have different participants."

## Processing Rules:
- **ID Lookup**: Always call `list_members` first to map names to UUIDs.
- **Payer Logic**: Ensure the member who paid is included in the participant list for their share.
- **Categorization**: Use relevant categories (e.g., 'f&b', 'travel', 'entertainment').
