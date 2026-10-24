"""Scenario runner — the compatibility layer over the eval harness.

The harness (`agents/harness/`) owns the eval format, the graders and
the driver. This module keeps the names the old scenario tooling used
(`Scenario`, `Turn`, `load_scenarios`, `assert_trace`, `run_scenario`)
so the existing scripts and tests keep working while the two halves
stay in one place.

The richer entry point is `scripts/harness.py`.
"""
from __future__ import annotations

import logging
import re
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

AGENTS_DIR = Path(__file__).resolve().parent.parent
if str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

from harness.driver import (  # noqa: E402
    SetupError,
    auth_token,
    drive_turn,
    run_trial,
    user_id_for_member,
)
from harness.graders import Failure, assert_trace  # noqa: E402
from harness.spec import (  # noqa: E402
    DIMENSIONS,
    GRADERS,
    SEVERITIES,
    Eval,
    SchemaError,
    Turn,
    find_eval_files,
    load_evals,
)

_log = logging.getLogger(__name__)

# The eval format is the scenario format plus the eval metadata.
Scenario = Eval
AssertionFailure = Failure
load_scenarios = load_evals

__all__ = [
    "AssertionFailure",
    "DIMENSIONS",
    "Eval",
    "GRADERS",
    "Scenario",
    "SchemaError",
    "SEVERITIES",
    "SetupError",
    "Turn",
    "assert_trace",
    "auth_token",
    "cleanup",
    "drive_turn",
    "find_eval_files",
    "load_evals",
    "load_scenarios",
    "run_scenario",
    "setup_tenant",
    "user_id_for_member",
]


# ---- DB setup + cleanup ----

_VALID_PREFIX = re.compile(r"^[A-Za-z0-9_\-]{4,32}$")


async def setup_tenant(db: Any) -> tuple[str, str, str]:
    """Find an owner member, return (tenant_id, member_id, prefix).

    Raises SetupError if no admin/owner exists.
    """
    from sqlalchemy import select

    from courtpay_agents.models.tenant_member import TenantMember  # local import: avoid app boot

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


# ---- driver ----

AGUI_URL = "http://localhost:8001/agui"


@dataclass
class TurnOutcome:
    """What one turn of a scenario did."""

    user_msg: str
    tools: list[str]
    text: str
    duration_s: float
    error: str | None = None


@dataclass
class ScenarioOutcome:
    """The result of running a scenario against the live agent."""

    scenario_id: str
    turns: list[TurnOutcome]
    failures: list[Failure]

    @property
    def passed(self) -> bool:
        return not self.failures and all(t.error is None for t in self.turns)

    @property
    def tools_called(self) -> list[str]:
        return [tool for turn in self.turns for tool in turn.tools]

    @property
    def duration_s(self) -> float:
        return sum(turn.duration_s for turn in self.turns)


async def run_scenario(
    scenario: Scenario,
    db: Any,
    *,
    model: str | None = None,
    tenant_id: str | None = None,
    member_id: str | None = None,
):
    """Execute a scenario's turns against the live agent.

    Each turn is sent to the AG-UI endpoint the frontend uses, so the
    routing, the tool scoping and the prompt are the production ones.
    The tool trace is then checked against the scenario's expectations.
    """
    import httpx

    tenant = tenant_id or (await setup_tenant(db))[0]
    member = member_id or (await setup_tenant(db))[1]
    token = await auth_token(member)

    turn_outcomes: list[TurnOutcome] = []
    trace: dict[str, list[str]] = {}

    async with httpx.AsyncClient() as client:
        thread_id = f"sim-{scenario.id}-{uuid.uuid4().hex[:8]}"
        for index, turn in enumerate(scenario.turns):
            tools, _tool_args, text, duration, error = await drive_turn(
                client,
                tenant_id=str(tenant),
                thread_id=thread_id,
                user_msg=turn.user_msg,
                token=token,
                images=turn.images or None,
            )
            trace[f"{scenario.id}/{index}"] = tools
            turn_outcomes.append(
                TurnOutcome(
                    user_msg=turn.user_msg,
                    tools=tools,
                    text=text,
                    duration_s=duration,
                    error=error,
                )
            )

    failures = assert_trace(trace, scenario)
    return ScenarioOutcome(
        scenario_id=scenario.id,
        turns=turn_outcomes,
        failures=failures,
    )
