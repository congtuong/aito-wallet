"""The data a grader produces: a trial, its failures and the verdict.

Leaf module: the graders import these, never each other.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PASS = "pass"
FAIL = "fail"
NEEDS_REVIEW = "needs_review"


@dataclass
class Failure:
    """One thing the assistant did wrong."""

    kind: str
    detail: str
    turn_index: int | None = None
    tool: str = "-"


@dataclass
class Trial:
    """What one run of one eval produced."""

    eval_id: str
    tools_per_turn: list[list[str]] = field(default_factory=list)
    tool_args_per_turn: list[list[dict[str, Any]]] = field(default_factory=list)
    answers: list[str] = field(default_factory=list)
    durations: list[float] = field(default_factory=list)
    errors: list[str | None] = field(default_factory=list)

    @property
    def all_tools(self) -> list[str]:
        return [tool for turn in self.tools_per_turn for tool in turn]


@dataclass
class Verdict:
    """The graded result of a trial."""

    eval_id: str
    status: str
    failures: list[Failure] = field(default_factory=list)
    notes: str = ""
