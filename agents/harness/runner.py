"""Running the corpus: trials, aggregation, pass@k and pass^k.

One eval is run `pass_at` times. Every trial gets a freshly seeded
tenant, because a trial mutates the group (it closes an expense, it
creates a settlement) and a second trial on the same data would measure
the first trial's leftovers instead of the assistant.

The result of an eval is:

- `pass` — every trial passed;
- `flaky` — some trials passed, some did not (pass@k is satisfied but
  pass^k is not);
- `fail` — no trial passed;
- `needs_review` — the grader asked for a human;
- `error` — the eval could not run at all (no seed, no server).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from harness.driver import SetupError, auth_token, run_trial
from harness.graders import FAIL, NEEDS_REVIEW, PASS, Failure, Verdict, grade
from harness.spec import Eval

_log = logging.getLogger(__name__)

PASS_AT = "pass_at"
PASS_K = "pass_k"

STATUS_PASS = "pass"
STATUS_FLAKY = "flaky"
STATUS_FAIL = "fail"
STATUS_REVIEW = "needs_review"
STATUS_ERROR = "error"


@dataclass
class EvalResult:
    """The outcome of one eval across its trials."""

    eval_id: str
    dimension: str
    severity: str
    grader: str
    status: str
    trials: list[Verdict] = field(default_factory=list)
    duration_s: float = 0.0
    error: str = ""
    pass_at: int = 1
    pass_k: int = 1

    @property
    def failures(self) -> list[Failure]:
        out: list[Failure] = []
        for verdict in self.trials:
            out.extend(verdict.failures)
        return out

    @property
    def passed_trials(self) -> int:
        return sum(1 for v in self.trials if v.status == PASS)

    def to_dict(self) -> dict[str, Any]:
        return {
            "eval_id": self.eval_id,
            "dimension": self.dimension,
            "severity": self.severity,
            "grader": self.grader,
            "status": self.status,
            "pass_at": self.pass_at,
            "pass_k": self.pass_k,
            "trials": len(self.trials),
            "passed_trials": self.passed_trials,
            "duration_s": round(self.duration_s, 2),
            "error": self.error,
            "failures": [
                {"kind": f.kind, "tool": f.tool, "detail": f.detail, "turn": f.turn_index}
                for f in self.failures
            ],
        }


async def _apply_setup(
    setup: list[dict[str, Any]],
    *,
    tenant_id: str,
    member_id: str,
) -> None:
    """Run the eval's setup steps against the MCP server.

    A step is either a raw tool call (``{"tool": ..., "args": {...}}``) or
    one of the two helpers the harness knows: ``close_seeded_expense``
    and ``settle_tenant``.
    """
    from scripts.scenario_seed import _safe_call

    for step in setup:
        await _apply_setup_step(
            step, _safe_call, tenant_id=tenant_id, member_id=member_id
        )


async def _apply_setup_step(
    step: dict[str, Any],
    safe_call: Any,
    *,
    tenant_id: str,
    member_id: str,
) -> None:
    """Run one setup step: a raw tool call or one of the known helpers."""
    tool = step.get("tool")
    if not tool:
        return
    if tool == "close_seeded_expense":
        await _setup_close_seeded_expense(
            safe_call, tenant_id=tenant_id, member_id=member_id
        )
        return
    if tool == "add_members":
        await _setup_add_members(
            safe_call, step, tenant_id=tenant_id, member_id=member_id
        )
        return
    if tool == "settle_tenant":
        await safe_call(
            "bulk_create_net_settlements",
            {"scope": "tenant"},
            tenant_id=tenant_id,
            member_id=member_id,
        )
        return
    await safe_call(
        tool,
        dict(step.get("args", {})),
        tenant_id=tenant_id,
        member_id=member_id,
    )


async def _setup_close_seeded_expense(
    safe_call: Any,
    *,
    tenant_id: str,
    member_id: str,
) -> None:
    """Close the cash out the scenario seeded for this tenant."""
    listed = await safe_call(
        "list_expenses", {}, tenant_id=tenant_id, member_id=member_id
    )
    cash_out_id = _find_cash_out_id(listed.get("text", ""))
    if cash_out_id:
        await safe_call(
            "close_expense",
            {"cash_out_id": cash_out_id},
            tenant_id=tenant_id,
            member_id=member_id,
        )


async def _setup_add_members(
    safe_call: Any,
    step: dict[str, Any],
    *,
    tenant_id: str,
    member_id: str,
) -> None:
    """Add the extra members the setup step asks for."""
    for index in range(int(step.get("count", 0))):
        await safe_call(
            "add_member",
            {
                "name": f"Extra {index}",
                "phone": f"+8492{index:08d}",
                "role": "member",
            },
            tenant_id=tenant_id,
            member_id=member_id,
        )


def _find_cash_out_id(payload: str) -> str | None:
    """Pull a cash_out id out of a list_expenses result."""
    import re

    match = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", payload)
    return match.group(0) if match else None


async def _execute_trial(eval_: Eval, *, client: Any, seed: Any) -> Verdict:
    """Run one seeded trial: set up, authenticate, run the turns, grade."""
    await _apply_setup(
        eval_.setup,
        tenant_id=seed.tenant_id,
        member_id=seed.member_id,
    )
    actor = seed.member_id
    if eval_.act_as == "member" and seed.member_actor_id:
        actor = seed.member_actor_id
    token = await auth_token(actor)
    trial = await run_trial(
        eval_,
        tenant_id=seed.tenant_id,
        member_id=actor,
        token=token,
        client=client,
    )
    return grade(eval_, trial)


def _error_verdict(eval_id: str, error: str) -> Verdict:
    """The verdict recorded for a trial that blew up."""
    return Verdict(
        eval_id=eval_id,
        status=FAIL,
        failures=[Failure(kind="harness_error", detail=error, turn_index=None)],
    )


def _status_for(verdicts: list[Verdict], error: str) -> str:
    """The eval status implied by its trial verdicts."""
    if error and not verdicts:
        return STATUS_ERROR
    statuses = {v.status for v in verdicts}
    return _status_from(statuses)


def _status_from(statuses: set[str]) -> str:
    """The eval status implied by the set of trial statuses."""
    if PASS in statuses and len(statuses) > 1:
        return STATUS_FLAKY
    if PASS in statuses:
        return STATUS_PASS
    if NEEDS_REVIEW in statuses:
        return STATUS_REVIEW
    return STATUS_FAIL


def _build_result(
    eval_: Eval,
    verdicts: list[Verdict],
    status: str,
    error: str,
    duration_s: float,
) -> EvalResult:
    """Assemble the eval result out of its trial verdicts."""
    passed = sum(1 for v in verdicts if v.status == PASS)
    return EvalResult(
        eval_id=eval_.id,
        dimension=eval_.dimension,
        severity=eval_.severity,
        grader=eval_.grader,
        status=status,
        trials=verdicts,
        duration_s=duration_s,
        error=error,
        pass_at=1 if passed else 0,
        pass_k=1 if passed == len(verdicts) and verdicts else 0,
    )


async def run_eval(
    eval_: Eval,
    *,
    client: Any,
    seed_tenant: Any,
    trials: int | None = None,
) -> EvalResult:
    """Run one eval (all its trials) and grade it."""
    from scripts.scenario_seed import cleanup_scenario_tenant

    runs = max(1, trials or eval_.pass_at)
    started = time.perf_counter()
    verdicts: list[Verdict] = []
    error = ""

    for index in range(runs):
        verdict, trial_error = await _run_one_trial(
            eval_,
            index,
            client=client,
            seed_tenant=seed_tenant,
            cleanup=cleanup_scenario_tenant,
        )
        if trial_error:
            error = trial_error
        if verdict is None:
            break
        verdicts.append(verdict)

    status = _status_for(verdicts, error)
    return _build_result(eval_, verdicts, status, error, time.perf_counter() - started)


async def _run_one_trial(
    eval_: Eval,
    index: int,
    *,
    client: Any,
    seed_tenant: Any,
    cleanup: Any,
) -> tuple[Verdict | None, str]:
    """Run one trial of an eval, with its tenant cleanup.

    Returns the trial verdict and the error it ran into. A setup error
    yields no verdict: the caller stops there.
    """
    seed = None
    error = ""
    try:
        seed = await seed_tenant()
        verdict = await _execute_trial(eval_, client=client, seed=seed)
    except SetupError as exc:
        error = f"setup error: {exc}"
        verdict = None
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
        _log.warning("eval %s trial %s failed: %s", eval_.id, index, exc)
        verdict = _error_verdict(eval_.id, error)
    finally:
        await _cleanup_seed(cleanup, eval_.id, seed)
    return verdict, error


async def _cleanup_seed(cleanup: Any, eval_id: str, seed: Any) -> None:
    """Remove the seeded tenant of a trial, ignoring a failed cleanup."""
    if seed is None:
        return
    try:
        await cleanup(seed)
    except Exception as exc:  # noqa: BLE001
        _log.warning("cleanup failed for %s: %s", eval_id, exc)


async def run_corpus(
    evals: list[Eval],
    *,
    seed_tenant: Any,
    trials: int | None = None,
    on_result: Any = None,
) -> list[EvalResult]:
    """Run every eval, one after the other."""
    import httpx

    results: list[EvalResult] = []
    async with httpx.AsyncClient() as client:
        for eval_ in evals:
            result = await run_eval(
                eval_, client=client, seed_tenant=seed_tenant, trials=trials
            )
            results.append(result)
            if on_result is not None:
                on_result(result)
    return results
