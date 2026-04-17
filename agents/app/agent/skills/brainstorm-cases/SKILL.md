---
name: brainstorm-cases
description: Analyze complex or ambiguous group finance scenarios and create a validation-first execution plan.
---

# Brainstorm & Plan Skill

Use this skill when the user provides complex, messy, or multi-faceted financial information that doesn't fit a standard template.

## When to Use
- User describes multiple interlinked transactions (e.g., "Alice paid for X, Bob paid for Y, we need to settle Z").
- User provides a narrative instead of a simple expense statement.
- Intent involves multiple tool calls across different categories.

## Process
1. **Analyze**: Identify all actors, amounts, and specific item categories.
2. **Brainstorm**: Map the narrative to a sequence of MCP tool calls:
   - `validate_cash_out` then `create_cash_out` for group costs.
   - `create_transfer` for peer-to-peer settlements.
   - `add_member` if the user approves creating new names.
3. **Draft Plan**: Create a concise summary of your intended actions.
   - Example: "I will validate 1 shared cash-out, create 2 missing members if you approve, and then record 1 transfer."
4. **Request Approval**: Present the plan to the user and ask: "Does this plan look correct to you? Should I proceed?"
5. **Execute**: Only call the MCP tools after the user confirms (e.g., "Yes", "Go ahead").

## Best Practices
- Never execute multi-step plans without confirmation.
- If info is missing (e.g., a specific total), stop and ask during the Brainstorm phase.
- Be transparent about how you are splitting the costs.
- If member names are missing, save the pending plan in `execution_state` before asking for approval to create them.
