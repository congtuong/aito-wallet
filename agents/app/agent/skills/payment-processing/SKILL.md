---
name: payment-processing
description: Record cash payments, top-ups, and peer-to-peer settlements between members.
---

# Payment Processing Skill

Use this skill when a member pays cash to settle debt or top up their balance.

## When to Use
- "Bob paid 100k cash to Alice"
- "I just gave the treasurer 500k"
- "Alice topped up 200k"

## Process

### Step 1 — Identify Parties
Call `list_members(search="name")` to find members. Use `search` for partial name matching.

### Step 2 — Determine Recipient
- If user names a specific person (e.g., "I gave the money to Alice") → use Alice.
- If user says "to the group" or "to the fund" → ask: "Ai là người nhận tiền thay mặt nhóm?"

### Step 3 — Execute Payment
```
create_transfer(
    from_name="Bob",
    to_name="Alice",
    amount=100000,
    description="Cash settlement for court booking"
)
```
Note: `create_transfer` creates a COMPLETED transfer immediately (balances update right away).

### Step 4 — Confirm
Optionally call `get_balance(name="Bob")` to show updated balance.

## Additional Tools

### Check Group Debt Summary
```
get_debt_summary()
```
Returns pending transfers count, in-progress count, and total owed.

### Delete a Transfer (admin, reverses balance)
```
delete_transfer(transfer_id="<UUID>")
```
Use ONLY when the user explicitly asks to reverse a completed transfer.

## Best Practices
- If multiple people could be the recipient, ask for clarification.
- Ensure description clearly states it was cash.
- If member doesn't exist → use `member-discovery` skill.
