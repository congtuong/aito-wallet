---
name: expense-recording
description: Validate and record shared cash-outs, including multi-line receipts and granular per-line splits.
---

# Expense Recording Skill

Use this skill for all shared group expenditures and cash-outs.

## 1. Basic Flow (Uniform Split)
Use this when all items are split among the same people using the same rule.
- **Action**: Prefer `validate_cash_out` first, then `create_cash_out`.

## 2. Advanced Flow (Granular Per-Line Splits)
Use this when items in one cash-out have different participants or different split rules.

### Decomposition Strategy:
If the user describes one real-world receipt, prefer keeping it as one `create_cash_out` call with `line_items`.
1. **Single Cash-Out First**: Use one multi-line cash-out unless the user explicitly wants separate entries.
2. **Per-Line Overrides**:
   - each line may have its own `participant_names`
   - each line may have its own `split_type`
   - each line may have its own `custom_splits`
3. **Auto Total**: If `line_items` are present, let the total be computed automatically.
4. **Validation First**:
   - call `validate_cash_out`
   - if `missing_members` is non-empty, pause and use `member-discovery`
   - if `errors` is non-empty, ask the user or fix the draft before mutation
5. **Mutation**: Only call `create_cash_out` after validation passes or after the user explicitly accepts the plan.

## Processing Rules:
- **Name-First**: Use member names as the primary working identifiers.
- **Validation-First**: For complex cash-outs, do not mutate before `validate_cash_out`.
- **Payer Logic**: Ensure the payer is included in the relevant participant set if the domain rules require that.
- **Categorization**: Use the supported categories in this codebase (e.g. `booking`, `ministop`, `coaching`, `equipment`, `other`).
- **Resume Safely**: If member creation approval is needed, save the draft in `execution_state` and continue after confirmation.
