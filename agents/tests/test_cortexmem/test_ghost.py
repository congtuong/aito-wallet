"""Tests for GhostBuilder (TDD)."""

import json

import pytest

from cortexmem.ghost import GhostBuilder, GhostType
from cortexmem.base import DecayProfile


def test_build_ghost_retry():
    failure_tool = {
        "name": "create_payment",
        "args": {"amount": 100000},
        "error_hint": "Insufficient balance",
    }
    recovery_tools = [
        {"name": "check_balance", "args": {"member_id": "m1"}},
        {"name": "create_payment", "args": {"amount": 50000}},
    ]

    ghost = GhostBuilder.build(
        session_id="sess-1",
        member_id="m1",
        tenant_id="t1",
        failure_tool=failure_tool,
        recovery_tools=recovery_tools,
        ghost_type=GhostType.RETRY,
    )

    assert ghost.session_id == "sess-1"
    assert ghost.member_id == "m1"
    assert ghost.tenant_id == "t1"
    assert ghost.ghost_type == "retry"
    assert ghost.haunting_score == 0
    assert ghost.decay_profile == DecayProfile.GHOST
    assert "create_payment" in ghost.failure_context
    assert "Insufficient balance" in ghost.failure_context
    assert "check_balance" in ghost.recovery_path


def test_ghost_to_document():
    failure_tool = {"name": "x", "args": {}, "error_hint": "err"}
    recovery_tools = [{"name": "y", "args": {}}]

    ghost = GhostBuilder.build(
        session_id="s1",
        member_id="m1",
        tenant_id="t1",
        failure_tool=failure_tool,
        recovery_tools=recovery_tools,
    )

    doc = GhostBuilder.to_document(ghost)
    assert doc["id"] == "s1_ghost"
    assert doc["metadata"]["channel"] == "ghost"
    assert doc["metadata"]["ghost_type"] == "retry"
    assert doc["metadata"]["decay_profile"] == DecayProfile.GHOST.value
    assert "Failure:" in doc["content"]
    assert "Recovery:" in doc["content"]


def test_ghost_build_workaround():
    failure_tool = {"name": "api_call", "args": {}, "error_hint": "timeout"}
    recovery_tools = [{"name": "fallback_cache", "args": {}}]

    ghost = GhostBuilder.build(
        session_id="s2",
        member_id="m1",
        tenant_id="t1",
        failure_tool=failure_tool,
        recovery_tools=recovery_tools,
        ghost_type=GhostType.WORKAROUND,
    )
    assert ghost.ghost_type == "workaround"
