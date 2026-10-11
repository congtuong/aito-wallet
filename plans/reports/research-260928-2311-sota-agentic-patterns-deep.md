# Deep SOTA Research: Top-Tier Agentic Architecture Patterns

**Date:** 2026-09-28 23:11
**Scope:** State-of-the-art (2025-2026) agent system design — Manus, Claude Code, Voyager, Reflexion, τ-bench. Concrete patterns applicable to CourtPay 30-scenario harness.

## Sources

- [Manus Context Engineering (rlancemartin.github.io)](http://rlancemartin.github.io/2025/10/15/manus/)
- [Manus Technical Investigation (gist renschni)](https://gist.github.com/renschni/4fbc70b31bad8dd57f3370239dccd58f)
- [Manus Dual Executor Deep Dive (baytechconsulting)](https://www.baytechconsulting.com/blog/manus-ai-an-analytical-guide-to-the-autonomous-ai-agent-2025)
- [OpenManus Architecture (dev.to)](https://dev.to/jamesli/openmanus-architecture-deep-dive-enterprise-ai-agent-development-with-real-world-case-studies-5hi4)
- [Voyager Paper (NVIDIA, Caltech, UT Austin, ASU)](https://arxiv.org/abs/2305.16291)
- [Reflexion: Language Agents with Verbal Reinforcement Learning](https://arxiv.org/abs/2303.11366)
- [Reflexion NeurIPS 2023](https://neurips.cc/virtual/2023/poster/70114)
- [τ-Bench: Benchmarking AI Agents (Sierra)](https://sierra.ai/blog/benchmarking-ai-agents)
- [τ-Bench Paper (arXiv 2406.12045)](https://arxiv.org/abs/2406.12045)
- [τ-Bench GitHub (sierra-research)](https://github.com/sierra-research/tau-bench)
- [Structured Outputs vs JSON Mode vs Function Calling (Vellum 2025)](https://www.vellum.ai/blog/structured-outputs-vs-json-mode-and-tool-calling)
- [Anthropic Building Effective Agents](https://www.anthropic.com/research/building-effective-agents)

---

## 1. Manus Architecture — The Frontier Reference

Manus is currently the highest-performing general-purpose autonomous agent. Its prompt leaked in 2025; the architecture is now public knowledge.

### 1.1 Atomic-Tool Principle

> "Manus uses a small set (<20) of atomic functions rather than bloating the function calling layer. Core tools: Bash, filesystem tools, code execution tool."

**CourtPay has 58 MCP tools.** This is exactly the failure mode Manus warns against: "many overlapping/ambiguous tools cause model confusion."

**Decision:** collapse our 58 tools into <20 atomic functions via composition:
- `mcp_member(action, ...)` — list/add/update/remove/get_balance
- `mcp_expense(action, ...)` — create/multi-line/update/close/cancel/reopen
- `mcp_transfer(action, ...)` — list/debt_query/settle/confirm/cancel/qr/review
- `mcp_event(action, ...)` — list/create/vote/close/convert
- `mcp_recurring(action, ...)` — create/list/exec/update/toggle/delete
- `mcp_report(action, ...)` — summary/monthly/activity/export
- `mcp_notify(action, ...)` — list/mark_read/mark_all_read

**Trade-off:** more branching per call (action param). **Win:** model chooses 1 tool confidently instead of 58 hesitantly.

### 1.2 One Tool Per Loop Iteration

> "You can execute only one tool call per iteration." — Manus prompt

Agno's default loop already does this. **Verify** that our agent doesn't batch.

### 1.3 KV Cache Strategy

> "Caching used for system instructions and older tool results to reduce cost/latency across many agent turns."

**Action:** pin system prompt prefix to a stable hash so Azure caches it. Don't modify system prompt mid-conversation.

### 1.4 Compact Memory (Schema-Based)

> "Compaction applied to stale tool results — swapping full results for compact references (file paths). Newer results remain in full to guide the agent's next decision."

**Action:** when result.tools[i].result > 500 tokens, store only `{ref: "transient:abc123", size_kb: 4.2}` in context; keep full result in memory for explicit retrieval.

### 1.5 Planner + Executor Split

> "Dedicated planner agent assigns tasks; executor sub-agents perform them. Replaced todo.md planning because roughly one-third of all actions were spent updating the todo list."

**CourtPay's `execution_state.task_plan` is the anti-pattern.** It forces the agent to spend ~33% of calls on plan updates. **Replace with:** Agno's `session_state` writes silently via post-hook, never surfaces to the LLM.

### 1.6 Dual Execution Modes

> "Simple tasks: planner passes only instructions. Complex tasks: planner shares full context. Both modes use a defined output schema with a submit-results tool, enforced via constrained decoding."

**Action:** classify scenario complexity at runtime; simple (1 tool) skips planner entirely; complex (multi-tool) uses planner+executor.

### 1.7 Future-Proofing

> "If performance doesn't improve with stronger models, the harness is hobbling the agent. Manus has been refactored five times since March."

**Action:** ship the smallest possible harness, re-evaluate every quarter.

## 2. Voyager — Skill Library Pattern

Voyager (NVIDIA + Caltech) is the SOTA reference for skill systems in long-horizon agents.

### 2.1 Skill Storage

> "Voyager builds an ever-growing skill library of executable code for storing and retrieving complex behaviors."

Skills are **executable JavaScript functions** in a persistent library, not markdown text. The agent writes new skills, indexes them, retrieves via cosine similarity.

### 2.2 Three Components

1. **Curriculum** — automatic proposer of progressively harder tasks
2. **Skill library** — code modules with docstring + signature + working example
3. **Iterative prompting** — feedback loop refines skills using env observations + errors + self-verification

### 2.3 Skill Composition

> "The skill library allows Voyager to compose newly acquired skills with existing ones, building more complex behaviors progressively."

**CourtPay mapping:** instead of a flat list of skills, organize into a dependency graph:
- `module-expense` requires `module-member` (participants reference members)
- `workflow-close-settle` requires `module-expense` + `module-transfer`
- `workflow-long-night` composes 5 lower-level skills

**Action:** mark skill frontmatter with `requires: [module-member, module-expense]`. Conductor checks deps before activating.

### 2.4 Performance

> "Voyager obtains diamonds 30× faster than prior SOTA, unlocking tech tree items previous methods could not."

This is what cortexmem procedural memory should achieve for CourtPay: user runs the same flow 5 times → 6th run completes in 1/3 the steps.

## 3. Reflexion — Verbal Reinforcement Learning

The SOTA failure-recovery pattern.

### 3.1 Algorithm

```
1. Agent attempts task with ReAct loop
2. On failure, generate verbal reflection:
   "<what went wrong> + <why> + <what to try next>"
3. Append reflection to episodic memory buffer
4. Re-attempt task; reflection visible in next trial's context
5. Stop after N trials OR success
```

### 3.2 What Goes In Reflection

From the paper's examples:
- "I should not have assumed the user wanted option X — they said Y"
- "The previous tool call returned 404, so the entity id was wrong. Try list_X first."
- "The format expected was JSON, but I returned text"

### 3.3 CourtPay Application

`interceptor.py` already implements the retry skeleton via `pending_action` + `retryable_tool_plan`. Missing piece: **write the reflection text** to cortexmem as a `failure` note with:
- `error_class`: validation | not_found | auth | conflict | unknown
- `error_signature`: top-50 chars of error message
- `args_fingerprint`: sha1(canonical args)
- `reflection_text`: LLM-generated 1-sentence correction
- `recovery_attempted`: the steps that recovered

On next same-args call: agent sees the note in context → avoids same error.

### 3.4 Why This Beats Pure Tool-Description Improvement

Even perfect tool docs can't enumerate every edge case the model will hit. Reflexion captures **specific** failures specific to **this user**, which generalizes better than generic doc edits.

## 4. τ-Bench — The Reliability Benchmark

τ-bench sets the standard for measuring agent tool-use quality.

### 4.1 Pass^k vs Pass@k

- **Pass@k**: probability of at least 1 success in k trials (random, lucky shot)
- **Pass^k**: probability of all k trials succeeding (consistency, reliability)

GPT-4o on τ-retail:
- Pass@1: ~50%
- Pass^8: ~25%

**That's a 50% reliability drop.** For production deployment, **consistency** matters more than peak performance.

### 4.2 Common Failure Modes (from manual analysis)

1. **Following rules consistently** — particularly weak with policy docs
2. **Planning over long horizons** — 10-turn flows drift
3. **Focusing on the right info** — attention dilution
4. **Handling conflicting facts** — context contradictions

### 4.3 CourtPay Mapping

- (1) = our "phải hỏi trước" / "auto-add" rule conflict → fix by single source of truth in SKILL.md frontmatter
- (2) = our 10-turn long_badminton_night → use Voyager-style skill composition
- (3) = 58 tools cause attention dilution → consolidate to <20 atomic tools (Manus principle)
- (4) = system prompt vs skill conflict → eliminate contradictions via single source

### 4.4 Recommended Practice

> "Use LLM-based user simulation rather than hand-written rules. Evaluate goal database state rather than conversation content."

**Our simulator already does both.** Validate by checking DB state after the scenario runs, not by parsing agent text.

## 5. Structured Outputs — Production Default

### 5.1 Hierarchy (2025)

```
Best:  Structured Outputs (schema-enforced JSON) + Tool Use combined
Good:  Tool Use alone (model fills tool args)
Avoid: JSON mode alone (no schema enforcement, frequently invalid)
```

### 5.2 Tool Schema Hardening

> "Always provide strict schemas for tool arguments."

**Action:** every MCP tool description should include a Pydantic-style schema with required fields, no Optional without explicit null handling, examples for enum values.

## 6. Skill Architecture — Concrete Spec

Drawing from Manus + Voyager + Anthropic Skills:

```yaml
---
name: module-expense
description: Create and manage shared expenses. Use when user mentions booking sân, ministop, coaching, equipment, or "chi phí nhóm".
requires: [module-member]
examples:
  - user: "tạo booking 200k chia 4"
    tool: validate_cash_out → add_member(x4) → validate_cash_out → create_expense
  - user: "đóng expense hôm qua"
    tool: list_expenses → close_expense
---

# Module Expense

[Brief 5-10 line body. No procedure. Examples above.]
```

**Total budget per skill: 1-2 KB.** Total budget for 14 skills: ~25 KB. Agno handles this fine in `instructions=[...]`.

## 7. Compaction Strategy

> "Compaction applied to stale tool results — swapping full results for compact references (file paths). Newer results remain in full to guide the agent's next decision."

**Implementation in post-hook:**

```python
def compact_tool_result(result, idx, total):
    if total < 5:  # early in conversation, keep full
        return result
    if result_token_count(result) > 500:
        # Save full to memory store, return reference
        ref_id = memory.put(result)
        return {"_ref": ref_id, "size_kb": len(result) // 4}
    return result
```

## 8. Concrete Recommendations for CourtPay

### Tier 1 — Collapse Tool Surface (HIGHEST IMPACT)

Reduce 58 MCP tools to ~15 atomic functions grouped by module. This is the single biggest lever because:
- Model attention improves (τ-bench failure mode #3)
- Fewer ambiguous tool choices (Manus principle)
- Tool descriptions can include examples without bloating context

### Tier 2 — Skill Frontmatter Rewrite

- description: "Use this when..." in 1 sentence
- requires: [dep_skills]
- examples: 1-3 trajectories (user msg → tool sequence)
- body: 5-10 lines, no procedure manual

### Tier 3 — Voyager-Style Skill Composition

Conductor checks `requires` before activating. Workflow skills compose module skills. Long-running flows (10 turns) get a dedicated workflow skill.

### Tier 4 — Reflexion Write-Back

When interceptor triggers retryable_tool_plan:
1. Write `failure` note (error_class + signature + reflection_text)
2. On successful recovery, write `workflow` note (steps that worked)
3. Inject top-3 active notes into system prompt via to_compact_prompt()

### Tier 5 — Compact Memory

Wrap tool results in post-hook. Keep last 3 results full; older ones → reference + path. User can ask "show me the full result" → retrieved.

### Tier 6 — Drop todo.md Pattern

Remove `execution_state.task_plan` from system prompt. Use Agno `session_state` writes only. Saves ~33% of agent actions per Manus data.

### Tier 7 — Measure Pass^k Not Just Pass@1

Update simulator to run each scenario 3-5 times, report pass^k. Goal: pass^3 >= 70%.

---

## What NOT to Copy

- **Todo.md updates in agent context** — wastes tokens (Manus's own data)
- **58 flat tools** — overwhelms attention (τ-bench failure mode)
- **Pure JSON mode** — invalid JSON in production (Vellum 2025)
- **Inlining 10 KB skill content** — context bloat, hides structure
- **Forcing tool_choice at framework level** — user explicitly rejected
- **Generic doc edits** — can't enumerate edge cases (need Reflexion per-instance)

---

## Unresolved Questions

1. **Tool consolidation scope**: collapse 58 → 15 atomic tools? Requires MCP server rewrite. Worth it? Estimate 2-3 days of MCP work.
2. **Reflexion trigger**: only on `success=false`, or also on agent_text "I should have..."? Latter requires parsing agent output for self-correction signals.
3. **Skill count**: 14 (1+7+6) or fewer? User feedback was "not skill per scenario"; aim for 10-12.
4. **Pass^k threshold**: target 70% on 3-trial rerun? Or 80% on 5-trial?
5. **Compact memory scope**: results only, or also user messages and tool calls? Each layer adds complexity.
6. **Conductor `requires` resolution**: static (parsed at agent load) or dynamic (per query)? Dynamic is more flexible but slower.

---

## Next Step

Phase 1 quick win (low effort, high signal):
1. Restore `skills=Skills(LocalSkills(...))` in factory
2. Add `tool_call_limit=2` to skills tool wrapper
3. Inline skill content as 1-line summary + on-demand retrieval

Phase 2 deep work (high effort, high impact):
1. MCP server rewrite: 58 → 15 atomic tools
2. Skill frontmatter rewrite with `requires` graph
3. Reflexion write-back in interceptor

Run 30-scenario baseline after each phase. Measure pass^k not just pass@1.
