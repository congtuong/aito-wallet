"""Tests for EngramBuilder (TDD)."""

import json

import pytest

from cortexmem.engram import EngramBuilder
from cortexmem.base import DecayProfile


@pytest.fixture
def sample_run_data():
    return {
        "run_id": "run-123",
        "session_id": "sess-456",
        "user_intent": "lập phiếu chi",
        "tools_called": [
            {"name": "create_payment", "args": {"amount": 100000}, "success": True},
            {"name": "notify_user", "args": {"channel": "telegram"}, "success": True},
        ],
        "final_response": "Đã lập phiếu chi thành công",
        "success": True,
    }


@pytest.mark.asyncio
async def test_build_engram_basic(sample_run_data):
    engram = await EngramBuilder.build(
        sample_run_data,
        member_id="m1",
        tenant_id="t1",
    )

    assert engram.session_id == "sess-456"
    assert engram.member_id == "m1"
    assert engram.tenant_id == "t1"
    assert engram.episodic.user_intent == "lập phiếu chi"
    assert engram.episodic.success is True
    assert len(engram.procedural.tool_sequence) == 2
    assert engram.procedural.outcome == "success"
    assert engram.decay_profile == DecayProfile.EPISODIC


@pytest.mark.asyncio
async def test_build_engram_failure():
    run_data = {
        "run_id": "run-999",
        "session_id": "sess-999",
        "user_intent": "lập phiếu chi",
        "tools_called": [
            {"name": "create_payment", "args": {"amount": 100000}, "success": False},
        ],
        "success": False,
    }
    engram = await EngramBuilder.build(run_data, member_id="m1", tenant_id="t1")
    assert engram.procedural.outcome == "failure"
    assert engram.episodic.success is False


@pytest.mark.asyncio
async def test_behavior_vector_determinism(sample_run_data):
    e1 = await EngramBuilder.build(sample_run_data, member_id="m1", tenant_id="t1")
    e2 = await EngramBuilder.build(sample_run_data, member_id="m1", tenant_id="t1")
    assert e1.procedural.behavior_vector == e2.procedural.behavior_vector
    assert len(e1.procedural.behavior_vector) == 16


@pytest.mark.asyncio
async def test_to_documents(sample_run_data):
    engram = await EngramBuilder.build(sample_run_data, member_id="m1", tenant_id="t1")
    docs = EngramBuilder.to_documents(engram)

    assert len(docs) == 3

    proc = next(d for d in docs if d["metadata"]["channel"] == "procedural")
    assert proc["metadata"]["decay_profile"] == DecayProfile.EPISODIC.value
    assert len(proc["embedding"]) == 16

    sem = next(d for d in docs if d["metadata"]["channel"] == "semantic")
    assert sem["content"] == "lập phiếu chi"

    epi = next(d for d in docs if d["metadata"]["channel"] == "episodic")
    parsed = json.loads(epi["content"])
    assert parsed["success"] is True


def test_hash_args_determinism():
    h1 = EngramBuilder._hash_args({"b": 2, "a": 1})
    h2 = EngramBuilder._hash_args({"a": 1, "b": 2})
    assert h1 == h2
