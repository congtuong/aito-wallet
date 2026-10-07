# Skill Architecture — Brainstorm Contract

**Date:** 2026-09-28 23:18
**Inputs:** `/ak-brainstorm "skills is necessary, not skill per scenarios, skill will instruct about how to use this module and example some cases"` + SOTA deep dive.

---

## Outcome

Skill library that teaches LLM how to use each MCP module + few-shot trajectory per scenario cluster. NOT skill-per-scenario. 1 conductor + N modules + M workflows. Total inlined budget ≤ 25 KB.

---

## Constraints

- **Skills necessary** — can't drop them; LLM needs module-level docs + examples to choose tools right.
- **No framework-level `tool_choice`** — LLM picks tools itself.
- **Inlining 33KB kills prompt** — current 4 skills at 10KB each bloat system prompt beyond what cautious models attend to.
- **Agno Skills retrieval loop bug** — `get_skill_instructions` makes model "study" 10+ times then describe intent in text without calling tools. Must guard with `tool_call_limit=2`.
- **58 MCP tools** — Manus says collapse to <20 atomic. Out of scope this phase; document for later.
- **Scenario-cluster examples** — user wants 1-3 trajectories per skill, not 1-per-scenario.

---

## Non-goals

- Rewrite MCP server (58→15 tools) — separate phase.
- LLM-driven `upsert_note` tool — defer.
- Cross-user ghost aggregation — defer.
- Auto-curriculum (Voyager-style) — defer.

---

## Acceptance Criteria

1. `skills=Skills(LocalSkills(...))` restored in factory, with `tool_call_limit=2` wrapper on the skills tool.
2. 4 existing skills rewritten to Voyager-style frontmatter + body ≤ 2 KB each. Total inlined ≤ 8 KB.
3. Each skill has 2-3 few-shot trajectories in frontmatter (user msg → tool sequence).
4. Conductor skill includes 1-sentence per module desc + 1 route-per-pha example.
5. 30-scenario baseline measured before and after with pass^k (3 trials).
6. No regression on the 8 currently-passing scenarios.

---

## Trade-offs

### Trade-off 1 — Inlined vs on-demand retrieval

- **(a) Inline all skills in instructions** — current. 33KB bloat.
- **(b) Inline summaries only (1-line per skill) + on-demand full body via `get_skill_instructions`** — small prompt, but model needs extra tool call.
- **(c) Hybrid — inline module skills (small, hot path), lazy-load workflow skills (cold path)** — best fit.

**Pick (c).** Module skills (member, expense, transfer, event, recurring, report) are 90% of LLM turns. Workflow skills (close-settle, long-night, recurring-setup) are cold path.

**Fails first when:** workflow scenarios get missed because model never calls retrieval. Mitigation: keep 1-line summary inlined with full body retrievable on 1 tool call.

### Trade-off 2 — Skill count: 4 vs 14 vs 10

- **4** (current) — too coarse; conductor doesn't separate read/mutate concerns.
- **14** (1+7+6) — brainstorm ideal; doubles prompt size.
- **10** (1+6+3) — middle ground.

**Pick 10:**
- 1 conductor (routes by pha)
- 6 modules: member, expense, transfer, event, recurring, report
- 3 workflows: close-settle (scenarios 13/21), long-night (scenarios 22/30), recurring-setup (scenarios 19/23/29)

**Fails first when:** new scenario doesn't fit any module/workflow. Mitigation: conductor has fallback rule "no matching skill → use module-level instincts + ask if truly ambiguous".

### Trade-off 3 — Frontmatter example count per skill

- **0 examples** — pure doc; LLM improvises.
- **1 example** — too narrow.
- **2-3 examples** — covers main paths without bloating.
- **5+ examples** — same bloat problem as today.

**Pick 2-3 per skill.** Pick from currently-passing scenarios in that cluster.

---

## Better Approaches

**None — recommended direction is the requested one.** Evidence:
- Voyager's "skill library + iterative refinement" matches user's "skills necessary + examples" framing.
- Anthropic Skills repo pattern matches "module-level + frontmatter description".
- Manus inlining approach matches our "small static + lazy load" constraint.

---

## Concrete Spec

### File layout

```
agents/app/agent/skills/
├── courtpay-conductor/SKILL.md      # 1 KB: routes by pha
├── module-member/SKILL.md           # 1.5 KB
├── module-expense/SKILL.md          # 2 KB
├── module-transfer/SKILL.md         # 1.5 KB
├── module-event/SKILL.md            # 1 KB
├── module-recurring/SKILL.md        # 1 KB
├── module-report/SKILL.md           # 1 KB
├── workflow-close-settle/SKILL.md   # 1.5 KB
├── workflow-long-night/SKILL.md     # 2 KB
└── workflow-recurring-setup/SKILL.md # 1.5 KB
```

### Frontmatter template (Anthropic Skills + Voyager)

```yaml
---
name: module-expense
description: Tạo + sửa + đóng expense. Use khi user nói: booking sân, ministop, coaching, "chi phí", "tạo expense".
requires: [module-member]
tools_used: [validate_cash_out, create_expense, close_expense, add_multi_line_item]
examples:
  - user: "tạo expense 200k chia 4 alice bob cuong dung"
    sequence: validate_cash_out → add_member(×4) → validate_cash_out → create_expense
  - user: "đóng expense hôm qua"
    sequence: list_expenses(filter=hôm_qa) → close_expense
  - user: "hủy expense #42"
    sequence: get_expense_detail(42) → cancel_expense
---

# Module Expense

[≤ 5 lines. No procedure manual. List MCP tools in group, note validate_cash_out is required first.]
```

### Factory change

```python
from agno.skills import Skills, LocalSkills

skills = Skills(LocalSkills(skills_dir))
agent = Agent(
    ...
    skills=skills,
    # Limit how many times model can call get_skill_instructions per run
    skill_tool_call_limit=2,
)
```

### Inline strategy

```python
def _inline_module_skills(skills_dir: str) -> str:
    """Inline only module skills (hot path). Workflow skills lazy-loaded."""
    sections = []
    for name in ["courtpay-conductor", "module-member", "module-expense",
                 "module-transfer", "module-event", "module-recurring", "module-report"]:
        path = os.path.join(skills_dir, name, "SKILL.md")
        if os.path.isfile(path):
            sections.append(f"\n<!-- {name} -->\n{open(path).read()}")
    return "".join(sections)

# full_instructions = SYSTEM_PROMPT + _inline_module_skills(skills_dir)
# Workflow skills stay in skills= for on-demand retrieval (capped at 2 calls/run)
```

---

## Phase Plan (per "case by case, not all at once")

### Phase 1 — Skill restore + rebalance (this turn's deliverable)

1. Rewrite 4 existing skills to Voyager frontmatter (no body change yet).
2. Add `tool_call_limit=2` on skills tool wrapper.
3. Keep inlining for now (don't break what works) but trim each to ≤ 2 KB.
4. Run 30 scenarios, measure pass^k.

### Phase 2 — Module split (after Phase 1 stable)

1. Split `cashout-pipeline` → `module-expense` + `workflow-close-settle`.
2. Split `member-operations` → `module-member` (already pure module).
3. Split `debt-settlement-flow` → `module-transfer` + `workflow-close-settle`.

### Phase 3 — Workflow skills (after Phase 2 stable)

1. `workflow-long-night` covers scenarios 22 + 30.
2. `workflow-recurring-setup` covers 19 + 23 + 29.

### Phase 4 (separate track) — Tool consolidation

MCP server rewrite: 58 → 15 atomic tools. Different team, different timeline.

---

## Unresolved

1. **tool_call_limit** — Agno 3.x kwarg name? Need to check API. If no kwarg, wrap skill tool with custom tool_hooks.
2. **Skill content language** — keep Vietnamese (user-facing agent) or English (tool docs)? Mix? Match prompts.py style.
3. **Examples source** — pull from currently-passing scenarios (need scenario simulator trace) or hand-author? Hand-author = ~30 min for 10 skills × 3 examples.
4. **Phase 1 scope** — just rebalance 4 existing, or split into 7 modules immediately? Per "case by case" directive → rebalance first, measure, then split.
