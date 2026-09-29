"""Scenario harness for agent user-case simulation.

Pure runtime — schema validation, tool-trace assertions, DB setup/cleanup.
No real LLM, no real tool calls: a Scenario is a JSON file + a driver script.

Public surface:
- Scenario, Turn: dataclasses parsed from JSON
- AssertionFailure: per-failure record returned by assert_trace
- SchemaError, SetupError: typed exceptions
- load_scenarios(paths): parse + validate one-or-more JSON files
- assert_trace(trace, scenario): pure check of (trace, scenario) pairs
- setup_tenant(db): find an owner member, raise SetupError if missing
- cleanup(db, prefix, own_tenant_id): delete scenario-prefixed rows
- run_scenario(...): execute turns sequentially via a real Agent
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select

_log = logging.getLogger(__name__)


# ---- public dataclasses ----

@dataclass
class Turn:
    user_msg: str
    must_call: list[str] = field(default_factory=list)
    must_call_in_order: bool = True
    forbid: list[str] = field(default_factory=list)
    must_have_args: dict[str, dict[str, Any]] = field(default_factory=dict)
    images: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.user_msg, str) or not self.user_msg.strip():
            raise ValueError("turn.user_msg must be a non-empty string")
        if not isinstance(self.must_call, list):
            raise ValueError("turn.must_call must be a list")
        if not isinstance(self.forbid, list):
            raise ValueError("turn.forbid must be a list")
        if not isinstance(self.must_have_args, dict):
            raise ValueError("turn.must_have_args must be a dict")


@dataclass
class Scenario:
    id: str
    description: str
    model: str
    turns: list[Turn]


@dataclass
class AssertionFailure:
    kind: str          # missing_tool | forbidden_tool | wrong_order | missing_arg
    tool: str
    detail: str
    turn_index: int | None = None


class SchemaError(ValueError):
    """Raised when a scenario file is malformed or duplicate-id is detected."""


class SetupError(RuntimeError):
    """Raised when scenario setup cannot proceed (e.g. no admin member)."""


# ---- schema validation ----

def _parse_turn(raw: dict, *, index: int) -> Turn:
    if not isinstance(raw, dict):
        raise SchemaError(f"turn #{index} must be an object")
    try:
        return Turn(
            user_msg=raw["user_msg"],
            must_call=list(raw.get("must_call", [])),
            must_call_in_order=bool(raw.get("must_call_in_order", True)),
            forbid=list(raw.get("forbid", [])),
            must_have_args=dict(raw.get("must_have_args", {})),
            images=list(raw.get("images", [])),
        )
    except KeyError as exc:
        raise SchemaError(f"turn #{index} missing required key: {exc.args[0]}") from exc


def _parse_scenario(raw: Any, *, source: Path | None) -> Scenario:
    if not isinstance(raw, dict):
        raise SchemaError(f"{source or '<inline>'}: top-level must be object")
    try:
        sid = raw["id"]
        desc = raw["description"]
        model = raw.get("model", "gpt-4o-mini")
        turns_raw = raw["turns"]
    except KeyError as exc:
        raise SchemaError(
            f"{source or '<inline>'}: missing required key: {exc.args[0]}"
        ) from exc
    if not isinstance(turns_raw, list) or not turns_raw:
        raise SchemaError(f"{source or '<inline>'}: turns must be a non-empty list")
    turns = [_parse_turn(t, index=i) for i, t in enumerate(turns_raw)]
    return Scenario(id=sid, description=desc, model=model, turns=turns)


def load_scenarios(paths: list[Path]) -> list[Scenario]:
    scenarios: list[Scenario] = []
    seen_ids: set[str] = set()
    for p in paths:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SchemaError(f"{p}: invalid JSON: {exc}") from exc
        s = _parse_scenario(data, source=p)
        if s.id in seen_ids:
            raise SchemaError(f"{p}: duplicate scenario id {s.id!r}")
        seen_ids.add(s.id)
        scenarios.append(s)
    return scenarios


# ---- assertion logic ----

def _tool_name(t: Any) -> str:
    return getattr(t, "tool_name", None) or "?"


def _args_lookup(args: Any, key: str) -> Any:
    """Lookup arg value supporting both dict and MagicMock-style attrs."""
    if args is None:
        return None
    if isinstance(args, dict):
        return args.get(key)
    return getattr(args, key, None)


def _tools_in_order(trace_for_turn: list[Any]) -> list[str]:
    return [_tool_name(t) for t in trace_for_turn]


def assert_trace(trace: dict, scenario: Scenario) -> list[AssertionFailure]:
    """Pure checker: trace is `{scenario_id: [tools]}` or `{scenario_id/turn_index: [tools]}`.

    Returns a list of failures. Empty list means pass.

    Behavior:
      - `forbid` checked per-turn (strict): forbidden tool must NOT be called in that turn.
      - `must_call` aggregated across all turns of the scenario: any required tool
        must appear in any turn's trace. This tolerates LLM grouping tools across
        turn boundaries (e.g., skill load + action tool in same arun).
      - `must_call_in_order` honored when all required tools appear in same turn.
    """
    failures: list[AssertionFailure] = []

    all_tool_names: list[str] = []
    per_turn_names: list[list[str]] = []

    for turn_idx, turn in enumerate(scenario.turns):
        key_single = scenario.id
        key_multi = f"{scenario.id}/{turn_idx}"

        if key_multi in trace:
            tools = trace[key_multi]
        elif key_single in trace and turn_idx == 0 and not any(
            k.startswith(f"{scenario.id}/") for k in trace
        ):
            tools = trace[key_single]
        else:
            failures.append(AssertionFailure(
                kind="missing_trace",
                tool="-",
                detail=f"turn #{turn_idx} has no trace entry",
                turn_index=turn_idx,
            ))
            per_turn_names.append([])
            continue

        names = _tools_in_order(tools)
        all_tool_names.extend(names)
        per_turn_names.append(names)

        # forbid: per-turn strict (forbidden tool must NOT appear THIS turn)
        for banned in turn.forbid:
            if banned in names:
                failures.append(AssertionFailure(
                    kind="forbidden_tool",
                    tool=banned,
                    detail=(
                        f"turn #{turn_idx}: forbidden tool {banned!r} was called. "
                        f"actual={names}"
                    ),
                    turn_index=turn_idx,
                ))

        # must_have_args (still per-turn: tool must be in this turn)
        for tool_name, arg_spec in turn.must_have_args.items():
            for tool_obj in tools:
                if _tool_name(tool_obj) != tool_name:
                    continue
                for arg_key, expected_val in arg_spec.items():
                    actual = _args_lookup(getattr(tool_obj, "args", None), arg_key)
                    if actual != expected_val:
                        failures.append(AssertionFailure(
                            kind="missing_arg",
                            tool=tool_name,
                            detail=(
                                f"turn #{turn_idx}: {tool_name}({arg_key}={actual!r}) "
                                f"!= expected {expected_val!r}"
                            ),
                            turn_index=turn_idx,
                        ))

    # must_call: aggregate across all turns of the scenario
    all_names_set = set(all_tool_names)
    for turn_idx, turn in enumerate(scenario.turns):
        for required in turn.must_call:
            if required not in all_names_set:
                failures.append(AssertionFailure(
                    kind="missing_tool",
                    tool=required,
                    detail=(
                        f"scenario {scenario.id!r}: required tool {required!r} "
                        f"never called. actual={all_tool_names}"
                    ),
                    turn_index=turn_idx,
                ))

        # ordering: only check if all required tools present in same turn
        if turn.must_call_in_order and len(turn.must_call) > 1:
            names = per_turn_names[turn_idx] if turn_idx < len(per_turn_names) else []
            seen_positions = [names.index(n) for n in turn.must_call if n in names]
            if (
                len(seen_positions) == len(turn.must_call)
                and seen_positions == sorted(seen_positions)
            ):
                pass
            else:
                failures.append(AssertionFailure(
                    kind="wrong_order",
                    tool=",".join(turn.must_call),
                    detail=(
                        f"turn #{turn_idx}: required order {turn.must_call!r} violated. "
                        f"actual={names}"
                    ),
                    turn_index=turn_idx,
                ))

    return failures


# ---- DB setup + cleanup ----

_VALID_PREFIX = re.compile(r"^[A-Za-z0-9_\-]{4,32}$")


async def setup_tenant(db: Any) -> tuple[str, str, str]:
    """Find an owner member, return (tenant_id, member_id, prefix).

    Raises SetupError if no admin/owner exists.
    """
    from app.models.tenant_member import TenantMember  # local import: avoid app boot

    stmt = select(TenantMember).where(TenantMember.role.in_(["owner", "admin"])).limit(1)
    res = await db.execute(stmt)
    member = res.scalar_one_or_none()
    if member is None:
        raise SetupError(
            "no owner/admin member in DB — seed one before running scenarios"
        )
    prefix = f"sim-{uuid.uuid4().hex[:8]}"
    return str(member.tenant_id), str(member.id), prefix


async def cleanup(db: Any, prefix: str, own_tenant_id: str | None = None) -> None:
    """Delete scenario-prefixed rows across known entity tables.

    Best-effort: per-table errors are logged and skipped. Each DELETE runs
    against the current session; on error we rollback so the next table is
    not blocked by an aborted transaction. Prefixes are server-generated
    (uuid hex) so they are safe to inline via parameter binding.
    """
    if not _VALID_PREFIX.match(prefix):
        raise ValueError(f"cleanup prefix invalid: {prefix!r}")

    from sqlalchemy import text

    tables = ["tenant_members", "expenses", "events", "votes"]
    attempted = 0
    for tbl in tables:
        try:
            stmt = text(f"DELETE FROM {tbl} WHERE name LIKE :pat")  # noqa: S608
            await db.execute(stmt, {"pat": f"{prefix}%"})
            attempted += 1
        except Exception as exc:  # noqa: BLE001
            _log.warning("cleanup skipped table %s: %s", tbl, exc)
            try:
                await db.rollback()
            except Exception:  # noqa: BLE001
                pass
    try:
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        _log.warning("cleanup commit failed: %s", exc)
    _log.debug("cleanup done for prefix=%s across %d tables", prefix, attempted)


# ---- driver (phase 02 uses) ----

async def run_scenario(scenario: Scenario, db: Any, *, model: str | None = None):
    """Execute a scenario's turns sequentially via create_agent.

    Implementation deferred to phase 02 (real-LLM smoke). This stub keeps
    import-time surface stable for tests.
    """
    raise NotImplementedError("run_scenario wired in phase 02")
