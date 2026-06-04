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

    async def _call(self, prompt: str) -> str:
        """Invoke LLM. Override or inject client as needed."""
        if hasattr(self._client, "generate"):
            return await self._client.generate(prompt)
        if hasattr(self._client, "acomplete"):
            resp = await self._client.acomplete(prompt)
            return str(getattr(resp, "content", resp))
        raise RuntimeError("LLM client must have generate() or acomplete()")
