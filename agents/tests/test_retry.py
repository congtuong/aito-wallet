"""Tests for retry module: lesson-aware + blind retry path."""
from __future__ import annotations

import pytest

from app.agent.execution.retry import (
    build_retry_prompt,
    find_matching_lesson,
    parse_corrected_args,
    should_retry,
)


# ── should_retry gate ────────────────────────────────────────────────────────


def test_should_retry_false_when_no_failures():
    assert should_retry([], {"retry_used": False}) is False


def test_should_retry_false_when_already_used():
    failed = [{"name": "create_expense", "success": False}]
    assert should_retry(failed, {"retry_used": True}) is False


def test_should_retry_true_when_failed_and_unused():
    failed = [{"name": "create_expense", "success": False}]
    assert should_retry(failed, {}) is True
    assert should_retry(failed, {"retry_used": False}) is True


# ── find_matching_lesson ─────────────────────────────────────────────────────


def test_find_matching_lesson_matches_error_class_token():
    failed = {"error_class": "validation"}
    lessons = [
        "validation error: paid_by_name must be non-empty",
        "unrelated tip about drinks",
    ]
    assert find_matching_lesson(failed, lessons) == lessons[0]


def test_find_matching_lesson_no_match():
    failed = {"error_class": "not_found"}
    lessons = ["validation error: paid_by_name required"]
    assert find_matching_lesson(failed, lessons) is None


def test_find_matching_lesson_empty_class():
    assert find_matching_lesson({"error_class": ""}, ["x"]) is None
    assert find_matching_lesson({}, ["x"]) is None


def test_find_matching_lesson_empty_list():
    assert find_matching_lesson({"error_class": "validation"}, []) is None


# ── build_retry_prompt ───────────────────────────────────────────────────────


def test_build_retry_prompt_with_lesson_uses_lesson_template():
    failed = {
        "name": "create_expense",
        "args": {"paid_by_name": "", "category": "drinks"},
        "error_class": "validation",
        "error_hint": "paid_by_name must be non-empty",
    }
    prompt = build_retry_prompt(failed, lesson="Always provide paid_by_name")
    assert "create_expense" in prompt
    assert "validation" in prompt
    assert "Always provide paid_by_name" in prompt
    assert "paid_by_name" in prompt  # args rendered


def test_build_retry_prompt_without_lesson_uses_blind_template():
    failed = {
        "name": "create_expense",
        "args": {"paid_by_name": "Bob"},
        "error_class": "unknown",
        "error_hint": "something",
    }
    prompt = build_retry_prompt(failed)
    assert "create_expense" in prompt
    assert "retrying" in prompt.lower()  # blind template signature
    assert "lesson learned" not in prompt.lower()  # NOT the lesson template


# ── parse_corrected_args ─────────────────────────────────────────────────────


def test_parse_corrected_args_with_valid_json():
    raw = '{"paid_by_name": "Bob", "category": "drinks"}'
    out = parse_corrected_args(raw, {"paid_by_name": ""})
    assert out == {"paid_by_name": "Bob", "category": "drinks"}


def test_parse_corrected_args_with_null_returns_none():
    assert parse_corrected_args("null", {"a": 1}) is None
    assert parse_corrected_args("none", {"a": 1}) is None


def test_parse_corrected_args_with_code_fences():
    raw = '```json\n{"paid_by_name": "Bob"}\n```'
    assert parse_corrected_args(raw, {}) == {"paid_by_name": "Bob"}


def test_parse_corrected_args_unparseable_returns_original():
    raw = "this is not json"
    original = {"a": 1}
    assert parse_corrected_args(raw, original) == original


def test_parse_corrected_args_non_dict_returns_original():
    raw = '"just a string"'
    original = {"a": 1}
    assert parse_corrected_args(raw, original) == original


def test_parse_corrected_args_empty_response_returns_original():
    assert parse_corrected_args("", {"a": 1}) == {"a": 1}
    assert parse_corrected_args(None, {"a": 1}) == {"a": 1}
