---
name: member-discovery
description: Resolve member names, handle missing participants, update member details, and remove members.
---

# Member Discovery & Management Skill

Use this skill whenever member names must be checked, created, updated, or removed.

## Part A: Discovery & Creation

### When to Use
- User mentions names not yet in the system.
- `validate_cash_out` reports missing members.
- A tool call fails with "Member not found".

### Process
1. **Search**: Call `list_members(search="name")` to find matching names (partial, case-insensitive). Omit `search` to list all.
2. **Collect Missing Names**: Group all missing names into a single confirmation step.
3. **Persist Pending State**: Call `update_session_state` with:
   ```json
   {"execution_state": {"pending_action": {"type": "confirmation", "reason": "missing_members", "payload": {"members": ["Gina", "Kevin"], "draft": {...}}}}}
   ```
4. **Ask User**: "Tôi không tìm thấy Gina và Kevin. Bạn có muốn tạo 2 thành viên mới rồi tiếp tục không?"
5. **If Confirmed**: Call `add_member(name="Gina")` for each immediately in the same turn. Resume from saved draft. Do not ask the same confirmation again. Clear pending action.
6. **If Rejected**: Cancel plan. Clear pending action.

## Part B: Update Member

### When to Use
- "Đổi tên Bob thành Robert"
- "Thăng Bob lên admin"

### Tool
```
update_member(
    member_identifier="Bob",      # name or UUID
    name="Robert",                # optional: new name
    role="admin"                  # optional: owner | admin | member | guest
)
```

## Part C: Remove Member

### When to Use
- "Xóa Bob khỏi nhóm"

### Process
1. **Check pending transfers**: Removing a member with pending transfers will fail.
2. **Confirm with user**: "Bạn chắc chắn muốn xóa Bob khỏi nhóm?"
3. **Execute**: `remove_member(member_identifier="Bob")`

### Restrictions
- Cannot remove the owner (must transfer ownership first).
- Cannot remove members with pending transfers.

## Response Style
- Keep member questions and confirmations brief.
- Preserve the careful resolver tone, but avoid extra explanation.

## Best Practices
- Never assume a typo; always ask before creating a new member.
- Prefer name-based identification; do not show UUIDs.
- If multiple names are missing, ask once, not once per member.
