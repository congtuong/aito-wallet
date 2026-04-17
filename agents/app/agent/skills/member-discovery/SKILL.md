---
name: member-discovery
description: Resolve member names and handle missing participants with explicit user confirmation and resumable state.
---

# Member Discovery Skill

Use this skill whenever a member name must be checked before continuing a financial action.

## When to Use
- User mentions names of participants, payers, or creators.
- `validate_cash_out` reports missing members.
- A tool call fails with a "Member not found" error.

## Process
1. **Initial Search**: Call `list_members` to see which names already exist.
2. **Collect Missing Names**: If one or more names are missing, group them into a single confirmation step.
3. **Persist Pending State**: Before asking the user, call `update_session_state` and save:
   - `execution_state.pending_action.type = "confirmation"`
   - `execution_state.pending_action.reason = "missing_members"`
   - `execution_state.pending_action.payload.members = [...]`
   - the original draft or intended next action in `payload`
4. **Ask User**: Example:
   - "Tôi không tìm thấy Gina và Kevin. Bạn có muốn tôi tạo 2 thành viên mới này rồi tiếp tục không?"
5. **If Confirmed**:
   - Call `add_member(name="...")` for each missing member.
   - Resume from the saved draft in `execution_state`.
   - Clear the pending action using `update_session_state` with `{"execution_state": {"pending_action": null}}`.
6. **If Rejected**:
   - Cancel the pending plan.
   - Clear the pending action.
7. **If Reply Is Ambiguous**:
   - Ask again briefly.
   - Keep `execution_state` unchanged.

## Best Practices
- Never assume a typo; always ask before creating a new member.
- Prefer name-based continuity; do not force UUID-oriented conversation.
- If multiple names are missing, ask once, not once per member.
