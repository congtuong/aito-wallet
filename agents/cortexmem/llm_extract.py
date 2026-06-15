"""LLM-based extraction for semantic content and skills."""

import json
from typing import Any

from cortexmem.engram import SemanticUnit
from cortexmem.skill_extractor import SkillUnit, SkillLevel


DEFAULT_SEMANTIC_PROMPT = """Analyze the following user interaction and extract structured semantic memory.

User intent: {user_intent}
Tools called: {tools_called}
Final response: {final_response}

Return ONLY a JSON object with this exact structure:
{{
  "preference_signals": ["...", "..."],
  "communication_style": ["concise", "formal"],
  "common_patterns": ["..."]
}}
If nothing notable, return empty arrays.
"""

DEFAULT_SKILL_PROMPT = """Analyze the following cluster of successful agent runs and extract a reusable skill.

Tool sequence: {tool_sequence}
Frequency: {frequency}
Example intents: {intents}

Return ONLY a JSON object with this exact structure:
{{
  "level": "functional",
  "name": "short_skill_name",
  "trigger": "When user asks about ...",
  "workflow": "1. Step one\\n2. Step two",
  "tools": ["tool1", "tool2"]
}}
Level must be one of: planning, functional, atomic.
"""

DEFAULT_NOTE_ATTRS_PROMPT = """Given a new memory note and the user's existing related notes, generate or refine the note's attributes.

New note:
- kind: {kind}
- name: {name}
- raw content: {raw_content}

Linked context (existing related notes for this user):
{linked_context}

Return ONLY a JSON object with this exact structure:
{{
  "content": "One-sentence natural-language description of the note.",
  "keywords": ["kw1", "kw2", "kw3"],
  "tags": ["tag1"],
  "importance": 0.5
}}
- importance is 0.0-1.0; 0.5 = neutral, 0.8 = strongly relevant
- keywords: 3-5 search tags
- tags: 1-2 category labels
If the note has no useful content, return empty strings/arrays and importance 0.3.
"""

DEFAULT_CONSOLIDATE_PROMPT = """Review this user's memory notes and produce a consolidated, deduplicated list.

Existing notes (JSON):
{notes_json}

Return ONLY a JSON object:
{{
  "keep_ids": ["id1", "id2", ...],
  "merged": [
    {{"kind": "...", "name": "...", "content": "...", "importance": 0.5}}
  ],
  "dropped_reasons": ["id3: stale (last seen > 60d, imp 0.05)"]
}}

Rules:
- Merge near-duplicate notes (same kind+name OR cosine-similar content); keep the one with higher importance, sum success_count for workflows/patterns.
- Drop notes where importance < 0.1 AND last_seen_at > 60 days ago.
- Preserve `kind`, `name`, `content` exactly as-is unless rewriting stale content.
- If a note is borderline, keep it (false negatives worse than false positives).
"""

DEFAULT_LESSON_PROMPT = """A tool call failed. Generate a short lesson the LLM agent can apply to avoid this mistake next time.

Tool: {tool}
Error class: {error_class}
Error message (truncated): {error_signature}
Args fingerprint: {args_fingerprint}

Return ONLY a JSON object:
{{
  "lesson": "When you see this error, do X next time. (max 120 chars)"
}}
If no actionable lesson, return {{"lesson": null}}.
"""


class LLMExtractor:
    """Pluggable LLM extraction for CortexMem."""

    def __init__(self, client: Any) -> None:
        self._client = client

    async def extract_semantic(
        self,
        user_intent: str,
        tools_called: list[dict[str, Any]],
        final_response: str,
    ) -> SemanticUnit:
        """Extract semantic unit via LLM."""
        prompt = DEFAULT_SEMANTIC_PROMPT.format(
            user_intent=user_intent,
            tools_called=json.dumps(tools_called, ensure_ascii=False),
            final_response=final_response,
        )
        try:
            raw = await self._call(prompt)
            parsed = json.loads(raw)
            return SemanticUnit(
                preference_signals=parsed.get("preference_signals") or [],
                communication_style=parsed.get("communication_style") or [],
                common_patterns=parsed.get("common_patterns") or [],
            )
        except Exception:
            return SemanticUnit(preference_signals=[], communication_style=[], common_patterns=[])

    async def extract_skill(
        self,
        tool_sequence: list[str],
        frequency: int,
        intents: list[str],
    ) -> dict[str, Any] | None:
        """Generate skill metadata via LLM."""
        prompt = DEFAULT_SKILL_PROMPT.format(
            tool_sequence=json.dumps(tool_sequence, ensure_ascii=False),
            frequency=frequency,
            intents=json.dumps(intents, ensure_ascii=False),
        )
        try:
            raw = await self._call(prompt)
            return json.loads(raw)
        except Exception:
            return None

    # ---- A-Mem helpers (note attributes, consolidation, lessons) ----

    async def generate_note_attrs(
        self,
        kind: str,
        name: str,
        raw_content: str,
        linked_context: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        """Generate content/keywords/tags/importance for a new memory note.

        Returns dict with keys: content, keywords, tags, importance. None on failure.
        """
        linked_str = json.dumps(linked_context or [], ensure_ascii=False, default=str)
        prompt = DEFAULT_NOTE_ATTRS_PROMPT.format(
            kind=kind,
            name=name,
            raw_content=raw_content,
            linked_context=linked_str[:2000],
        )
        try:
            raw = await self._call(prompt)
            parsed = json.loads(raw)
            return {
                "content": str(parsed.get("content", ""))[:500],
                "keywords": list(parsed.get("keywords") or [])[:5],
                "tags": list(parsed.get("tags") or [])[:2],
                "importance": max(0.0, min(1.0, float(parsed.get("importance", 0.5)))),
            }
        except Exception:
            return None

    async def consolidate_notes(
        self, notes: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        """Consolidate a list of notes: merge near-duplicates, drop stale, rewrite.

        Returns dict with keys: keep_ids, merged, dropped_reasons. None on failure.
        """
        notes_json = json.dumps(notes, ensure_ascii=False, default=str)[:6000]
        prompt = DEFAULT_CONSOLIDATE_PROMPT.format(notes_json=notes_json)
        try:
            raw = await self._call(prompt)
            return json.loads(raw)
        except Exception:
            return None

    async def generate_lesson(
        self,
        tool: str,
        error_class: str,
        error_signature: str,
        args_fingerprint: str,
    ) -> str | None:
        """Generate a self-critique lesson from a tool failure.

        Returns short lesson string (≤120 chars), or None on failure / not actionable.
        """
        prompt = DEFAULT_LESSON_PROMPT.format(
            tool=tool,
            error_class=error_class,
            error_signature=error_signature[:200],
            args_fingerprint=args_fingerprint,
        )
        try:
            raw = await self._call(prompt)
            parsed = json.loads(raw)
            lesson = parsed.get("lesson")
            if not lesson or not isinstance(lesson, str):
                return None
            return lesson.strip()[:120]
        except Exception:
            return None

    async def _call(self, prompt: str) -> str:
        """Invoke LLM. Override or inject client as needed."""
        if hasattr(self._client, "generate"):
            return await self._client.generate(prompt)
        if hasattr(self._client, "acomplete"):
            resp = await self._client.acomplete(prompt)
            return str(getattr(resp, "content", resp))
        raise RuntimeError("LLM client must have generate() or acomplete()")
