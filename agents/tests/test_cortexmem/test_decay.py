"""Tests for CortexMem decay engine (TDD)."""

from datetime import datetime, timedelta, timezone

import pytest

from cortexmem.decay import DecayEngine, DecayProfile


# --- compute_decay_score ---

def test_decay_score_zero_delta():
    now = datetime.now(timezone.utc)
    score = DecayEngine.compute_decay_score(now, DecayProfile.EPISODIC)
    assert score == pytest.approx(1.0, abs=0.01)


def test_decay_score_after_one_half_life():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=7)  # one episodic half-life
    score = DecayEngine.compute_decay_score(created, DecayProfile.EPISODIC)
    assert score == pytest.approx(0.5, abs=0.01)


def test_decay_score_after_two_half_lives():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=14)  # two episodic half-lives
    score = DecayEngine.compute_decay_score(created, DecayProfile.EPISODIC)
    assert score == pytest.approx(0.25, abs=0.01)


def test_decay_score_semantic_after_69_days():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=69)
    score = DecayEngine.compute_decay_score(created, DecayProfile.SEMANTIC)
    assert score == pytest.approx(0.5, abs=0.01)


def test_decay_score_procedural_after_693_days():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=693)
    score = DecayEngine.compute_decay_score(created, DecayProfile.PROCEDURAL)
    assert score == pytest.approx(0.5, abs=0.01)


def test_decay_score_permanent_never_decays():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=365 * 10)
    score = DecayEngine.compute_decay_score(created, DecayProfile.PERMANENT)
    assert score == pytest.approx(1.0, abs=0.01)


def test_decay_score_ghost_durable():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=693)
    score = DecayEngine.compute_decay_score(created, DecayProfile.GHOST)
    assert score == pytest.approx(0.5, abs=0.01)


def test_decay_score_very_old_approaches_zero():
    now = datetime.now(timezone.utc)
    created = now - timedelta(days=365)
    score = DecayEngine.compute_decay_score(created, DecayProfile.EPISODIC)
    assert score < 0.01


# --- apply_decay_filter ---

def test_apply_decay_filter_keeps_fresh():
    now = datetime.now(timezone.utc)
    docs = [
        {"id": "d1", "created_at": now - timedelta(days=1)},
        {"id": "d2", "created_at": now - timedelta(days=2)},
    ]
    result = DecayEngine.apply_decay_filter(docs, DecayProfile.EPISODIC, min_score=0.1)
    assert len(result) == 2


def test_apply_decay_filter_removes_decayed():
    now = datetime.now(timezone.utc)
    docs = [
        {"id": "d1", "created_at": now - timedelta(days=1)},
        {"id": "d2", "created_at": now - timedelta(days=30)},
    ]
    result = DecayEngine.apply_decay_filter(docs, DecayProfile.EPISODIC, min_score=0.1)
    assert len(result) == 1
    assert result[0]["id"] == "d1"


def test_apply_decay_filter_empty():
    result = DecayEngine.apply_decay_filter([], DecayProfile.EPISODIC)
    assert result == []


# --- half_life_seconds ---

def test_half_life_values():
    assert DecayEngine.HALF_LIFE_SECONDS[DecayProfile.EPISODIC] == 7 * 24 * 3600
    assert DecayEngine.HALF_LIFE_SECONDS[DecayProfile.SEMANTIC] == 69 * 24 * 3600
    assert DecayEngine.HALF_LIFE_SECONDS[DecayProfile.PROCEDURAL] == 693 * 24 * 3600
    assert DecayEngine.HALF_LIFE_SECONDS[DecayProfile.GHOST] == 693 * 24 * 3600
    assert DecayProfile.PERMANENT not in DecayEngine.HALF_LIFE_SECONDS
