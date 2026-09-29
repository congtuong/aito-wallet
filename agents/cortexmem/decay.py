"""Decay engine for CortexMem — NornicDB-inspired type-based half-lives."""

import math
from datetime import datetime, timezone
from typing import Any

from cortexmem.base import DecayProfile


class DecayEngine:
    """Compute decay scores based on memory type half-lives."""

    HALF_LIFE_SECONDS: dict[DecayProfile, int] = {
        DecayProfile.EPISODIC: 7 * 24 * 3600,      # 7 days
        DecayProfile.SEMANTIC: 69 * 24 * 3600,     # 69 days
        DecayProfile.PROCEDURAL: 693 * 24 * 3600,  # 693 days
        DecayProfile.GHOST: 693 * 24 * 3600,       # 693 days
    }

    @classmethod
    def compute_decay_score(
        cls,
        created_at: datetime,
        profile: DecayProfile,
        reference_time: datetime | None = None,
    ) -> float:
        """Compute current decay score [0.0, 1.0] for a memory.

        Uses exponential decay: score = 0.5^(elapsed / half_life)
        """
        if profile == DecayProfile.PERMANENT:
            return 1.0

        half_life = cls.HALF_LIFE_SECONDS.get(profile)
        if half_life is None or half_life <= 0:
            return 1.0

        ref = reference_time or datetime.now(timezone.utc)
        elapsed_seconds = (ref - created_at).total_seconds()
        if elapsed_seconds <= 0:
            return 1.0

        return 0.5 ** (elapsed_seconds / half_life)

    @classmethod
    def apply_decay_filter(
        cls,
        docs: list[dict[str, Any]],
        profile: DecayProfile,
        min_score: float = 0.1,
        reference_time: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Filter out documents whose decay score fell below threshold."""
        if not docs:
            return []

        filtered = []
        for doc in docs:
            created_at = doc.get("created_at")
            if not isinstance(created_at, datetime):
                continue
            score = cls.compute_decay_score(created_at, profile, reference_time)
            if score >= min_score:
                filtered.append(doc)

        return filtered
