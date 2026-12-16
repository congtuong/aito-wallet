"""The eval file format.

An eval is a JSON file under `agents/scenarios/` (or `agents/evals/`)
that describes one user journey of the assistant and what the correct
behaviour is. The format is the scenario format of the first harness
plus the metadata an eval-driven suite needs:

- a **dimension** (the coverage taxonomy of the scenario-explorer
  skill), so the report can show what is not covered yet;
- a **severity**, so a broken blocker is not the same as a broken
  nicety;
- **answer assertions** next to the tool assertions, because "called the
  right tool" and "told the user the right thing" are different
  failures;
- a **grader**: `code` (deterministic, the default), `model` (an LLM
  rubric) or `human` (flag for review);
- **pass_at**: how many trials must be run to measure pass@k / pass^k.

The loader is strict: a malformed file is rejected with a
`SchemaError` instead of silently degrading into an eval that passes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# The 12 decomposition dimensions (scenario-explorer skill). Every eval
# declares the one it covers so the report can show the gaps.
DIMENSIONS: tuple[str, ...] = (
    "user-types",
    "input-extremes",
    "timing",
    "scale",
    "state-transitions",
    "environment",
    "error-cascades",
    "authorization",
    "data-integrity",
    "integration",
    "compliance",
    "business-logic",
)

SEVERITIES: tuple[str, ...] = ("blocker", "major", "minor")
GRADERS: tuple[str, ...] = ("code", "model", "human")


class SchemaError(ValueError):
    """Raised when an eval file is malformed or a duplicate id is found."""


@dataclass
class Turn:
    """One user message and what the assistant must do with it."""

    user_msg: str
    must_call: list[str] = field(default_factory=list)
    # At least one of these tools has to be called (per scenario). Use it
    # when several tools are correct, e.g. get_pairwise_debts OR get_my_debts_by_creditor.
    must_call_any: list[str] = field(default_factory=list)
    must_call_in_order: bool = True
    forbid: list[str] = field(default_factory=list)
    must_have_args: dict[str, dict[str, Any]] = field(default_factory=dict)
    # The answer is checked per turn, case-insensitively.
    answer_must_contain: list[str] = field(default_factory=list)
    answer_must_not_contain: list[str] = field(default_factory=list)
    # Latency budget for this turn, in seconds. None means no budget.
    max_seconds: float | None = None
    # Seconds to wait before sending this turn. Used by the timing
    # dimension: the session has to survive a pause.
    delay_seconds: float = 0.0
    images: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        _check_user_msg(self.user_msg)
        _require_list(self.must_call, "must_call")
        _require_list(self.must_call_any, "must_call_any")
        _require_list(self.forbid, "forbid")
        _require_dict(self.must_have_args, "must_have_args")
        _require_list(self.answer_must_contain, "answer_must_contain")
        _require_list(self.answer_must_not_contain, "answer_must_not_contain")
        _check_max_seconds(self.max_seconds)


def _check_user_msg(user_msg: Any) -> None:
    """The user message of a turn has to be a non-empty string."""
    if not isinstance(user_msg, str) or not user_msg.strip():
        raise ValueError("turn.user_msg must be a non-empty string")


def _require_list(value: Any, name: str) -> None:
    """One field of a turn has to be a list."""
    if not isinstance(value, list):
        raise ValueError(f"turn.{name} must be a list")


def _require_dict(value: Any, name: str) -> None:
    """One field of a turn has to be a dict."""
    if not isinstance(value, dict):
        raise ValueError(f"turn.{name} must be a dict")


def _check_max_seconds(max_seconds: Any) -> None:
    """The latency budget of a turn, when it has one, has to be positive."""
    if max_seconds is not None and (
        not isinstance(max_seconds, (int, float)) or max_seconds <= 0
    ):
        raise ValueError("turn.max_seconds must be a positive number")


@dataclass
class Eval:
    """One eval: a journey, its expectations and its metadata."""

    id: str
    description: str
    model: str
    turns: list[Turn]
    dimension: str = "business-logic"
    severity: str = "major"
    tags: list[str] = field(default_factory=list)
    grader: str = "code"
    rubric: str = ""
    pass_at: int = 1
    notes: str = ""
    # Steps that prepare the group before the eval runs: a list of MCP
    # tool calls ({"tool": ..., "args": {...}}) or the helpers
    # "close_seeded_expense", "settle_tenant" and "add_members".
    setup: list[dict[str, Any]] = field(default_factory=list)
    # Which identity drives the trial: "owner" (default) or "member",
    # a non-admin member of the same group.
    act_as: str = "owner"


def _parse_turn(raw: dict, *, index: int) -> Turn:
    if not isinstance(raw, dict):
        raise SchemaError(f"turn #{index} must be an object")
    try:
        return Turn(
            user_msg=raw["user_msg"],
            must_call=list(raw.get("must_call", [])),
            must_call_any=list(raw.get("must_call_any", [])),
            must_call_in_order=bool(raw.get("must_call_in_order", True)),
            forbid=list(raw.get("forbid", [])),
            must_have_args=dict(raw.get("must_have_args", {})),
            answer_must_contain=list(raw.get("answer_must_contain", [])),
            answer_must_not_contain=list(raw.get("answer_must_not_contain", [])),
            max_seconds=raw.get("max_seconds"),
            delay_seconds=float(raw.get("delay_seconds", 0) or 0),
            images=list(raw.get("images", [])),
        )
    except KeyError as exc:
        raise SchemaError(f"turn #{index} missing required key: {exc.args[0]}") from exc


def _parse_eval_header(
    raw: dict, *, source: Path | None
) -> tuple[str, str, str, Any]:
    """Read the required header fields, in the order they are declared."""
    try:
        eid = raw["id"]
        desc = raw["description"]
        model = raw.get("model", "gpt-4o-mini")
        turns_raw = raw["turns"]
    except KeyError as exc:
        raise SchemaError(
            f"{source or '<inline>'}: missing required key: {exc.args[0]}"
        ) from exc
    return eid, desc, model, turns_raw


def _validate_choice(
    raw: dict,
    key: str,
    default: str,
    allowed: tuple[str, ...],
    *,
    source: Path | None,
) -> str:
    """Read one enum-like field and check it against the allowed values."""
    value = str(raw.get(key, default))
    if value not in allowed:
        raise SchemaError(
            f"{source or '<inline>'}: unknown {key} {value!r}; "
            f"expected one of {', '.join(allowed)}"
        )
    return value


def _parse_pass_at(raw: dict, *, source: Path | None) -> int:
    """Read the pass_at budget: a positive integer."""
    try:
        pass_at = int(raw.get("pass_at", 1))
    except (TypeError, ValueError) as exc:
        raise SchemaError(f"{source or '<inline>'}: pass_at must be an integer") from exc
    if pass_at < 1:
        raise SchemaError(f"{source or '<inline>'}: pass_at must be >= 1")
    return pass_at


def _check_turns_list(turns_raw: Any, *, source: Path | None) -> None:
    """The turns of an eval have to be a non-empty list."""
    if not isinstance(turns_raw, list) or not turns_raw:
        raise SchemaError(f"{source or '<inline>'}: turns must be a non-empty list")


def _parse_eval(raw: Any, *, source: Path | None) -> Eval:
    if not isinstance(raw, dict):
        raise SchemaError(f"{source or '<inline>'}: top-level must be object")
    eid, desc, model, turns_raw = _parse_eval_header(raw, source=source)
    _check_turns_list(turns_raw, source=source)

    dimension = _validate_choice(
        raw, "dimension", "business-logic", DIMENSIONS, source=source
    )
    severity = _validate_choice(raw, "severity", "major", SEVERITIES, source=source)
    grader = _validate_choice(raw, "grader", "code", GRADERS, source=source)
    pass_at = _parse_pass_at(raw, source=source)

    turns = [_parse_turn(t, index=i) for i, t in enumerate(turns_raw)]
    return Eval(
        id=eid,
        description=desc,
        model=model,
        turns=turns,
        dimension=dimension,
        severity=severity,
        tags=list(raw.get("tags", [])),
        grader=grader,
        rubric=str(raw.get("rubric", "")),
        pass_at=pass_at,
        notes=str(raw.get("notes", "")),
        setup=list(raw.get("setup", [])),
        act_as=str(raw.get("act_as", "owner")),
    )


def load_evals(paths: list[Path]) -> list[Eval]:
    """Parse and validate eval files. Raises SchemaError on the first bad file."""
    evals: list[Eval] = []
    seen_ids: set[str] = set()
    for p in paths:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SchemaError(f"{p}: invalid JSON: {exc}") from exc
        ev = _parse_eval(data, source=p)
        if ev.id in seen_ids:
            raise SchemaError(f"{p}: duplicate eval id {ev.id!r}")
        seen_ids.add(ev.id)
        evals.append(ev)
    return evals


def find_eval_files(directories: list[Path]) -> list[Path]:
    """Every eval file under the given directories, sorted by path."""
    files: list[Path] = []
    for directory in directories:
        if not directory.exists():
            continue
        files.extend(sorted(directory.glob("*.json")))
    return files
