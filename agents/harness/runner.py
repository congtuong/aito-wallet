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
        tool = step.get("tool")
        if not tool:
            continue
        if tool == "close_seeded_expense":
            listed = await _safe_call(
                "list_expenses", {}, tenant_id=tenant_id, member_id=member_id
            )
            cash_out_id = _find_cash_out_id(listed.get("text", ""))
            if cash_out_id:
                await _safe_call(
                    "close_expense",
                    {"cash_out_id": cash_out_id},
                    tenant_id=tenant_id,
                    member_id=member_id,
                )
            continue
        if tool == "add_members":
            for index in range(int(step.get("count", 0))):
                await _safe_call(
                    "add_member",
                    {
                        "name": f"Extra {index}",
                        "phone": f"+8492{index:08d}",
                        "role": "member",
                    },
                    tenant_id=tenant_id,
                    member_id=member_id,
                )
            continue
        if tool == "settle_tenant":
            await _safe_call(
                "bulk_create_net_settlements",
                {"scope": "tenant"},
                tenant_id=tenant_id,
                member_id=member_id,
            )
            continue
        await _safe_call(
            tool,
            dict(step.get("args", {})),
            tenant_id=tenant_id,
            member_id=member_id,
        )


def _find_cash_out_id(payload: str) -> str | None:
    """Pull a cash_out id out of a list_expenses result."""
    import re

    match = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", payload)
    return match.group(0) if match else None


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
        seed = None
        try:
            seed = await seed_tenant()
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
            verdicts.append(grade(eval_, trial))
        except SetupError as exc:
            error = f"setup error: {exc}"
            break
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {str(exc)[:200]}"
            _log.warning("eval %s trial %s failed: %s", eval_.id, index, exc)
            verdicts.append(
                Verdict(
                    eval_id=eval_.id,
                    status=FAIL,
                    failures=[
                        Failure(kind="harness_error", detail=error, turn_index=None)
                    ],
                )
            )
        finally:
            if seed is not None:
                try:
                    await cleanup_scenario_tenant(seed)
                except Exception as exc:  # noqa: BLE001
                    _log.warning("cleanup failed for %s: %s", eval_.id, exc)

    if error and not verdicts:
        status = STATUS_ERROR
    else:
        statuses = {v.status for v in verdicts}
        if PASS in statuses and len(statuses) > 1:
            status = STATUS_FLAKY
        elif PASS in statuses:
            status = STATUS_PASS
        elif NEEDS_REVIEW in statuses:
            status = STATUS_REVIEW
        else:
            status = STATUS_FAIL

    passed = sum(1 for v in verdicts if v.status == PASS)
    return EvalResult(
        eval_id=eval_.id,
        dimension=eval_.dimension,
        severity=eval_.severity,
        grader=eval_.grader,
        status=status,
        trials=verdicts,
        duration_s=time.perf_counter() - started,
        error=error,
        pass_at=1 if passed else 0,
        pass_k=1 if passed == len(verdicts) and verdicts else 0,
    )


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
