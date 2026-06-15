"""Post-failure retry logic for the agent loop.

Two-stage retry:
  1. Lesson-aware: if a matching `learned_lessons` entry exists for the failure's
     error_class, prompt LLM with the lesson + failed call to get corrected args.
  2. Blind retry: if no lesson (or LLM unavailable), re-execute same args once.
     Brute force — may still fail, but at least we test deterministic errors
     (e.g. member created between calls).

Max 1 retry per turn (`session_state["retry_used"]` flag).

This module is pure: it does NOT execute tools. Caller (loop.py) does the
re-execution after parsing corrected args.
"""
from __future__ import annotations

import json
from typing import Any


RETRY_PROMPT = """You are fixing a failed tool call. Use the lesson below to correct the args.

## Failed call
Tool: {tool}
Original args (JSON): {args_json}
Error class: {error_class}
Error signature: {error_signature}

## Lesson learned
{lesson}

## Instructions
Return ONLY corrected args as JSON object. If no fix is possible (e.g. permission, missing entity), return `null`.

Corrected args (JSON object or null):"""


BLIND_RETRY_PROMPT = """You are retrying a failed tool call with the same args.

## Failed call
Tool: {tool}
Args (JSON): {args_json}
Error: {error_signature}

## Instructions
Return the same args unchanged, OR a minor fix (e.g. trim whitespace, normalize names). Return JSON object or `null` if no fix.

Corrected args (JSON object or null):"""


def should_retry(
    failed_calls: list[dict[str, Any]],
    session_state: dict[str, Any],
) -> bool:
    """True if we should attempt a retry this turn."""
    if not failed_calls:
        return False
    if session_state.get("retry_used"):
        return False
    return True


def find_matching_lesson(
    failed_call: dict[str, Any],
    learned_lessons: list[str],
) -> str | None:
    """Pick the first lesson that seems relevant to the error_class.

    Heuristic: lesson lowercased contains a token of the error_class
    (e.g. lesson "validation error: always provide X" matches class "validation").
    Real matching can be improved later with embeddings.
    """
    error_class = (failed_call.get("error_class") or "").lower()
    if not error_class:
        return None
    for lesson in learned_lessons:
        if error_class in lesson.lower():
            return lesson
    return None


def build_retry_prompt(
    failed_call: dict[str, Any],
    *,
    lesson: str | None = None,
) -> str:
    """Build LLM prompt for retry. With or without lesson."""
    template = RETRY_PROMPT if lesson else BLIND_RETRY_PROMPT
    args = failed_call.get("args") or {}
    return template.format(
        tool=failed_call.get("name", "unknown"),
        args_json=json.dumps(args, ensure_ascii=False, default=str)[:1000],
        error_class=failed_call.get("error_class", "unknown"),
        error_signature=(failed_call.get("error_hint") or "")[:200],
        lesson=lesson or "(no lesson available)",
    )


def parse_corrected_args(
    llm_response: str | None,
    original_args: dict[str, Any],
) -> dict[str, Any] | None:
    """Parse LLM JSON response into corrected args. Falls back to original on parse fail.

    Returns None if LLM explicitly says "no fix possible" (null).
    Returns original args if LLM response is unparseable (blind retry path).
    """
    if not llm_response:
        return original_args
    raw = llm_response.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.strip("`")
        if "\n" in raw:
            raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw[:-3]
    raw = raw.strip()
    if raw.lower() in ("null", "none", ""):
        return None
    try:
        parsed = json.loads(raw)
    except Exception:
        return original_args  # unparseable → re-execute original
    if not isinstance(parsed, dict):
        return original_args
    return parsed
