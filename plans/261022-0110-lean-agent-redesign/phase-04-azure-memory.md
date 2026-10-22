---
title: "Phase 04 — Memory wired to Azure OpenAI via LiteLLM"
status: done
---

# Phase 04 — Memory wired to Azure OpenAI via LiteLLM

## Context

The memory layer was dead: `get_memory_manager()` and
`get_llm_extractor()` returned `None` without `OPENAI_API_KEY`, the logs
read `Recalled from user_profile: None`, and the prompt advertised
`{personalized_facts}` / `{similar_episodes}` / `{relevant_skills}`
placeholders that never arrived.

The Azure account has a working `text-embedding-3-small` deployment
(probed: 200 vectors, 1536 dimensions) and `gpt-6-luna` for the chat.

## Requirements

- Embeddings and extraction run on Azure through LiteLLM
  (`azure/<deployment>`), not on a second vendor.
- The profile and the episodes must actually persist.
- The memory block must reach the model, and it must not slow the turn
  down beyond the budget.

## Files

| File | Change |
|------|--------|
| `agents/app/agent/memory/setup.py` | `LiteLLMWrapper` (`litellm.acompletion`) and `LiteLLMEmbedder` (`litellm.aembedding`); `AZURE_API_VERSION` exported at import (LiteLLM needs it) |
| `agents/cortexmem/manager.py` | `ensure_collection` before every upsert; per-collection vector size; the procedural hash vector (16 dims) is padded to the embedder dimension |
| `agents/cortexmem/profile_store_pg.py` | `profile_version=` (the column is `profile_version`, not `version`); the naive-UTC `updated_at` (the column is `TIMESTAMP WITHOUT TIME ZONE`, and an aware datetime is rejected by the driver) |
| `agents/app/models/user_skill_profile.py` | model mirrors the real table |
| `agents/app/models/user.py` | **new** — the `users` row behind a member (the profile store and the JWT subject are keyed by user id) |
| `agents/app/models/tenant.py` / `tenant_member.py` | `share_token`, `pin_hash`, `pin_disabled_at`, `auth_version` |

## Steps

1. Wire the LiteLLM wrapper/embedder for Azure.
2. Create the Qdrant collections on demand with the right vector size.
3. Fix the profile store's column name and timestamp.
4. Verify a turn writes the profile and the vectors.

## Validation

- `select count(*) from user_skill_profiles` → 1 row (was 0), profile
  version increments, `learned_lessons` filled.
- Qdrant `cortex_semantic` / `cortex_episodic` / `cortex_procedural` →
  one point each.
- No `cortexmem ingest failed` warnings in the agents log.

## Risk / rollback

The profile write is best-effort: a failure logs a warning and the turn
continues. The reflection runs in the background, so it never adds
latency to the answer.
