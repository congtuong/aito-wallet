# Research: Top-Tier Agentic Patterns for Skill + Memory Architecture

**Date:** 2026-09-28 23:04
**Scope:** How leading agentic systems (Anthropic, LangChain, Mem^p paper) structure skills, memory, learning, and tool use. Concrete patterns applicable to CourtPay 30-scenario harness.

## Sources

- [Anthropic — Building Effective Agents](https://www.anthropic.com/research/building-effective-agents)
- [Anthropic — Building Effective Agents (engineering blog)](https://www.anthropic.com/engineering/building-effective-agents)
- [Mem^p: Exploring Agent Procedural Memory (arXiv 2508.06433)](https://arxiv.org/html/2508.06433v2)
- [LangChain — Memory for Agents](https://www.langchain.com/blog/memory-for-agents)
- [LangMem SDK launch](https://www.langchain.com/blog/langmem-sdk-launch)
- [Patronus — Agentic Memory: Types, Management Strategies](https://www.patronus.ai/ai-agent-development/agentic-memory)
- [Atlan — Episodic Memory for AI Agents](https://atlan.com/know/episodic-memory-ai-agents/)

---

## 1. Workflow Patterns (Anthropic)

Five named patterns, ordered from least to most agentic:

| Pattern | When | CourtPay mapping |
|---|---|---|
| **Prompt chaining** | Linear LLM calls with programmatic gates | `validate_cash_out` gate before `create_expense` |
| **Routing** | Classify input, dispatch to specialist prompt | Already done — `courtpay-conductor` routes by pha |
| **Parallelization** | Fan-out LLM calls for guardrail/voting | Not used; could add for ambiguous pha detection |
| **Orchestrator-workers** | Central LLM decomposes, delegates | CourtPay conductor partially does this |
| **Evaluator-optimizer** | Generate → critique → refine | Use for tool-failure recovery (reflexion) |

**Takeaway for CourtPay:** conductor already covers routing. We need stronger evaluator-optimizer in the failure-recovery path.

## 2. ACI (Agent-Computer Interface) Principles

Anthropic's most concrete advice — **spend more time on tool design than prompt design**:

> "We actually spent more time optimizing our tools than the overall prompt."

Rules:

1. **Poka-yoke the tool** — change args so mistakes are harder. Example: switch relative paths → absolute paths so the model can't get lost.
2. **Examples in docstring** — tool description = great docstring for a junior dev.
3. **No formatting overhead** — don't make the model count thousands of lines or escape JSON.
4. **Give model tokens to think** — before forcing tool call. Reasoning models do this natively; instruct them when not.

**CourtPay application:**
- `validate_cash_out` is already a "poka-yoke" — pre-validates before mutation. **Keep it as the first call** in every expense workflow.
- MCP tool descriptions should include 1 example each. Current MCP server likely lacks this.
- Add `--no-prose` rule: "Tool call comes first, no explanation before."

## 3. Memory Taxonomy

CoALA / LangChain classification (all three apply to CourtPay cortexmem):

| Type | Purpose | Update frequency | CourtPay note kind |
|---|---|---|---|
| **Procedural** | How to do tasks | Rare; after failures | `workflow`, `pattern` |
| **Semantic** | Facts about the world | Often | `person`, `category`, `preference` |
| **Episodic** | Specific past events | Often; on interaction | `failure`, recent turns |

**Mem^p finding:** procedural memory that combines **fine-grained trajectories + high-level script abstractions** outperforms either alone. Reflexion-based update (when a retrieved memory leads to failure, revise in place) gave +0.7 points and cut 14 steps.

## 4. Memory Read/Write Timing

| Approach | Pros | Cons | CourtPay fit |
|---|---|---|---|
| **Hot path** (agent decides via tool) | Immediate | Latency, mixes memory + agent logic | NOT — agent is cautious already |
| **Background** (post-hook) | No latency, clean separation | Lag between event and recall | YES — current reflection.py |
| **User feedback** | High signal | Rare | Accept "xác nhận" as feedback trigger |

**CourtPay action:** keep reflection.py as background writer; add reflection-on-failure: when tool returns success=false, write a `failure` note with `error_class` + `args_fingerprint`.

## 5. Procedural Memory Schema (Mem^p)

```python
m_t = B(τ_t, r_t)   # build from trajectory + reward
Mem = Σ m_t          # library across tasks

# Retrieval
m_retrieved = argmax cosine_sim(embed(t_new), embed(t_i))

# Update (3 strategies tested)
vanilla:     append_all_trajectories
validation:  keep_only_successful
adjustment:  on_failure → combine original + failed + revise  # WINS
```

**CourtPay action:** cortexmem's `MemoryNote(kind="workflow", workflow_steps=[...])` is exactly the trajectory. We just need to render top-N into system prompt under "Prior successful sequences".

## 6. Reflexion Pattern (Failure → Recovery)

LangChain's documented approach for learning from errors:

1. Agent attempts task, tool fails
2. Agent retrieves prior failures with same `error_signature`
3. Agent adjusts: combines original action + error → new action
4. Stores the revised action in memory

**CourtPay already has the skeleton:** `interceptor.py` writes `pending_action` with `failed_call` + recovery steps. Missing wire: when recovery succeeds, write the (failure, recovery) pair to cortexmem `failure` + `workflow` notes.

## 7. Tool-Use Prompting for Cautious Models

Specific fix for "describe-don't-act" symptom (what we hit with azure/gpt-5.6-luna):

```
YOU MUST respond with a tool_call block on every turn where intent is clear.
Text-only response = failed turn.
No prose before or after the tool call.
```

Plus few-shot examples in system prompt showing:
```
User: tạo expense 200k chia 4
Assistant: [tool_call: validate_cash_out({...})]
Tool: {ok: true, missing_members: [Alice, Bob]}
Assistant: [tool_call: add_member({name: Alice})]
         [tool_call: add_member({name: Bob})]
         [tool_call: validate_cash_out({...})]
         [tool_call: create_expense({...})]
```

**The few-shot trajectory is the most powerful lever.** Cortexmem `workflow` notes can supply this dynamically.

## 8. Skill Architecture (Anthropic Skills Repo)

Top-tier skill structure:

```
skills/
├── module-member/
│   ├── SKILL.md          # frontmatter (name, description) + body
│   ├── examples/         # few-shot trajectories
│   └── tools/            # tool wrappers if needed
```

Key rules:
- **Frontmatter description** = "Use this when..." from agent's POV
- **Progressive disclosure**: agent reads metadata first (~100 tokens), full body only if relevant
- **Composability**: skills can nest (e.g. `pdf-processing` inside `document-skills`)
- **Imperative form** for instructions, not descriptive

**CourtPay action:** restore `skills=Skills(LocalSkills(...))` in factory; use this exact structure.

---

## Concrete Recommendations for CourtPay 30 Scenarios

### Tier 1 — Tool Surface (MCP server)

1. Add 1 example per tool description in MCP server (currently bare arg lists)
2. Switch `validate_cash_out` to a strict pre-condition gate that returns `{ok, missing_members, normalized_draft}` — already done
3. Group `add_member` + `validate_cash_out` + `create_expense` into a single MCP workflow tool (`expense_create_full`)? **No** — keep granular so LLM can recover from partial state

### Tier 2 — Skill Layer

1. Bring back `skills=` in factory.py
2. Add `tool_call_limit=2` to the Skills get_skill_instructions tool wrapper
3. Restructure into 14 skills: 1 conductor + 7 modules + 6 workflows
4. Each skill ≤ 3 KB; examples in frontmatter, no procedure manuals

### Tier 3 — Memory Render

1. `to_compact_prompt()` already has blocks for "Avoid these mistakes" + "Workflows that usually work" — wire cortexmem `failure` and `workflow` notes into these blocks
2. Cap render: top-3 failures, top-2 workflows, ~400 tokens total
3. Failures show `tool_name + error_class + fix_hint`; workflows show `tool_a → tool_b → tool_c`

### Tier 4 — Prompt Layer

1. System prompt frontmatter: "Tool call comes first; text-only when intent is truly ambiguous"
2. Append 1-2 few-shot examples derived from top cortexmem `workflow` notes
3. Drop the existing `prompt.py` rule "phải hỏi trước khi tạo thành viên mới" — replaced by auto-add rule in `member-operations` skill

### Tier 5 — Harness (simulator)

1. Keep retry-on-empty + intent-text fallback (current passing strategy)
2. Add per-scenario expected tool latency budget; mark `> 30s` as slow → test recipe
3. After run, dump `tool_summary` of each successful scenario to cortexmem via reflection hook so future runs auto-bootstrap

---

## Unresolved Questions

1. **MCP tool descriptions**: do we own the MCP server, or is it external? Modifying tool descriptions requires MCP server changes.
2. **Few-shot examples source**: static (in SKILL.md) vs dynamic (from cortexmem workflow notes)? Mem^p says proceduralization (both) wins — start static, add dynamic layer next.
3. **Skill size limit**: 3 KB feels right but no empirical evidence. Re-measure after 30-scenario run.
4. **Reflexion cycle**: should failure → recovery be 1 write or 2 writes (one `failure`, one `workflow` of the recovery path)? Mem^p says 1 combined write is fine.
5. **Workflow skill count**: 6 recipes cover current 30 scenarios, but new scenarios may need 7th. Cap at 10.

---

## Next Step

Phase 1 from the brainstorm:
1. Restore `skills=Skills(LocalSkills(skills_path))` in factory with `tool_call_limit=2` on the skills tool
2. Run 30-scenario suite, measure pass rate
3. If < 80%, proceed to phase 2 (rewrite skills into 14 modules)
4. Wire cortexmem render (phase 3-4)
5. Iterate case-by-case on remaining failures per user feedback
