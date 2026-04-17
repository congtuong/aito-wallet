---
name: payment-processing
description: Record cash payments and top-ups from members to the group fund or admin.
---

# Payment Processing Skill

Use this skill when a member pays cash to settle their debt or top up their balance.

## When to Use
- User says: "Bob paid 100k cash to the group."
- User says: "I just gave the treasurer 500k."

## Process
1. **Identify Recipient**: Call `list_members` to see the current member list.
2. **Determine Host**:
   - If the user mentions a specific person (e.g., "I gave the money to Alice"), use Alice's name.
   - If the user says "to the group" or "to the fund", ask: "Who received the cash on behalf of the group?"
3. **Execute Payment**: Call `create_transfer` with:
   - `from_name`: The name of the member who paid.
   - `to_name`: The name of the Recipient/Host.
   - `amount`: The cash amount.
   - `description`: e.g., "Cash top-up" or "Debt settlement".
3. **Confirmation**: Report the updated balances (optional: call `get_balance` after).

## Best Practices
- If multiple people could be the host, ask for clarification.
- Ensure the description clearly states it was a cash payment to avoid confusion with bank transfers.
- If a named member does not exist, use the same confirmation-and-resume pattern as `member-discovery`.
