---
name: member-discovery
description: Proactively find member IDs and handle missing participants by creating ghost members.
---

# Member Discovery Skill

Use this skill whenever a name is mentioned that needs to be resolved to a unique ID.

## When to Use
- User mentions names of participants, payers, or creators.
- A tool call fails with a "Member not found" error.

## Process
1. **Initial Search**: Call `list_members` to see if the name already exists and get its UUID.
2. **Handle Missing**: If a name is NOT in the list:
   - **Ask User**: "I couldn't find '[Name]' in your group. Is this a new/guest member I should add?"
3. **Ghost Creation**: If the user says "Yes":
   - Call `add_member(name="[Name]")`.
   - Extract the new **UUID** from the success message.
4. **Resumption**: Continue with the original intent (e.g., `create_expense`) using the newly obtained ID.

## Best Practices
- Never assume a typo; always ask before creating a new member.
- Keep the user ID in the session context if possible to avoid redundant listing.
