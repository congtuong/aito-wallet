# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Offline key rotation: a harness rotates its own keys, chat never does."""

from __future__ import annotations

import asyncio

from courtpay_agents.agent.llm.domain import UserLLMConfig
from courtpay_agents.agent.llm.model_factory import (
    LiteLLMModelFactory,
    _api_key_override,
    api_key_override,
)
from courtpay_agents.arch_eval.grader import ArmResult, ToolCall
from courtpay_agents.arch_eval.runner import _with_retry, eval_keys


def _gemini(key: str) -> UserLLMConfig:
    return UserLLMConfig(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        credentials={"api_key": key},
        config={},
    )


def test_the_override_replaces_a_gemini_key_and_leaves_other_providers():
    with api_key_override("rotated"):
        assert LiteLLMModelFactory().build(_gemini("stored")).api_key == "rotated"
        azure = UserLLMConfig(
            provider="azure", model="gpt-6-luna", credentials={"api_key": "stored"}, config={}
        )
        assert LiteLLMModelFactory().build(azure).api_key == "stored"
    assert _api_key_override.get() is None
    assert LiteLLMModelFactory().build(_gemini("stored")).api_key == "stored"


def test_eval_keys_come_only_from_the_harness_variable(monkeypatch):
    monkeypatch.delenv("EVAL_GEMINI_KEYS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    assert eval_keys() == []
    monkeypatch.setenv("EVAL_GEMINI_KEYS", " one , two ")
    assert eval_keys() == ["one", "two"]


def test_the_stored_token_means_the_byok_key(monkeypatch):
    monkeypatch.setenv("EVAL_GEMINI_KEYS", "stored, second ")
    assert eval_keys() == [None, "second"]


def test_rotation_can_start_from_the_stored_key(monkeypatch):
    monkeypatch.delenv("EVAL_GEMINI_KEYS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    seen: list[str | None] = []

    async def run(sample, *args):
        key = _api_key_override.get()
        seen.append(key)
        if key is None:
            return [ArmResult(answer="litellm.RateLimitError 429")]
        return [ArmResult(answer="ok")]

    result = asyncio.run(_with_retry(run, None, (), attempts=1, keys=[None, "fresh"]))
    assert [item.answer for item in result] == ["ok"]
    assert seen == [None, "fresh"]


def test_a_daily_quota_rotates_before_it_gives_up(monkeypatch):
    monkeypatch.delenv("EVAL_GEMINI_KEYS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    seen: list[str | None] = []

    async def run(sample, *args):
        key = _api_key_override.get()
        seen.append(key)
        if key == "spent":
            return [ArmResult(answer='litellm.RateLimitError 429 quotaId": "GenerateRequestsPerDayPerProjectPerModel"')]
        return [ArmResult(answer="ok")]

    result = asyncio.run(
        _with_retry(run, None, (), attempts=1, keys=["spent", "fresh"])
    )
    assert [item.answer for item in result] == ["ok"]
    assert seen == ["spent", "fresh"]


def test_one_spent_key_still_reports_the_provider_failure(monkeypatch):
    monkeypatch.setenv("EVAL_GEMINI_KEYS", "only")
    calls = 0

    async def run(sample, *args):
        nonlocal calls
        calls += 1
        return [ArmResult(answer='litellm.RateLimitError 429 quotaId": "GenerateRequestsPerDayPerProjectPerModel"')]

    result = asyncio.run(_with_retry(run, None, (), attempts=3, keys=eval_keys()))
    assert calls == 1
    assert result[0].provider_failed


def test_the_quota_note_reports_the_provider_limit_and_retry():
    from courtpay_agents.arch_eval.runner import _quota_note

    result = ArmResult(
        answer="",
        error="429 GenerateRequestsPerDayPerProjectPerModel limit: 500, model: x; "
        "Please retry in 4h43m19s. status RESOURCE_EXHAUSTED",
    )
    assert _quota_note([result]) == "limit 500, retry in 4h43m19s"
    assert _quota_note([ArmResult(error="boom")]) == ""


def test_a_stopped_sample_is_skipped_without_a_missing_arm_keyerror():
    """A daily stop mid-pair must not crash the progress line."""
    from courtpay_agents.arch_eval import runner
    from courtpay_agents.arch_eval.samples import Sample, Step

    sample = Sample(
        id="s", category="safety", steps=(Step(prompt="p", expected_tools=("list_members",)),)
    )
    call = ToolCall("list_members", {})
    marks = runner._progress_marks(sample, {"a": [ArmResult(answer="x", calls=[call])]}, ["a", "b"])

    assert marks == "a=ok"
