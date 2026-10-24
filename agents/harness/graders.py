"""Graders: how a trial becomes a verdict.

Three graders, following the eval-harness skill:

- **code** — deterministic checks on the tool trace, the answer and the
  latency. This is the default and the one that guards the product.
- **model** — an LLM rubric for open-ended answers ("did it explain the
  settlement the way a human expects?"). Opt-in per eval.
- **human** — flags the trial for review instead of deciding it.

A trial is one run of one eval against the live agent. The result is
`pass`, `fail` or `needs_review` plus the list of failures.

The implementation is split by concern:

- ``code_grader`` — the deterministic checks
- ``model_grader`` — the LLM rubric grader
- ``verdicts`` — the trial, the failures and the verdict

This module is the façade the rest of the service imports: it holds the
human grader, dispatches to the grader the eval declares, and re-exports
the entry points, so
``from harness.graders import code_grade`` keeps working.
"""
from __future__ import annotations

import logging

from harness.code_grader import (  # noqa: F401
    _T,
    _aggregate_tools,
    _answer_failures,
    _arg_spec_failures,
    _args_as_dict,
    _args_lookup,
    _as_list,
    _call_args,
    _eval_tool_failures,
    _forbidden_answer_failures,
    _forbidden_tool_failures,
    _has_turn_keys,
    _latency_failures,
    _missing_any_tool_failures,
    _missing_answer_failures,
    _missing_arg_failures,
    _missing_tool_failures,
    _normalise,
    _order_violated,
    _runtime_error_failures,
    _tool_name,
    _trace_calls,
    _turn_failures,
    _turn_slice,
    _wrong_order_failures,
    assert_trace,
    check_expectations,
    code_grade,
)
from harness.model_grader import (  # noqa: F401
    _MODEL_RUBRIC,
    _ask_model,
    _model_prompt,
    _model_turn_results,
    _model_verdict,
    model_grade,
)
from harness.spec import Eval
from harness.verdicts import (  # noqa: F401
    FAIL,
    NEEDS_REVIEW,
    PASS,
    Failure,
    Trial,
    Verdict,
)

_log = logging.getLogger(__name__)


# ---------- human grader ----------

def human_grade(eval_: Eval, trial: Trial) -> Verdict:
    """Never decides: hands the trial to a human."""
    transcript = "\n".join(
        f"  turn #{i}: user={eval_.turns[i].user_msg!r}\n"
        f"           tools={trial.tools_per_turn[i] if i < len(trial.tools_per_turn) else []}\n"
        f"           answer={(trial.answers[i] if i < len(trial.answers) else '')[:400]!r}"
        for i in range(len(eval_.turns))
    )
    return Verdict(
        eval_id=eval_.id,
        status=NEEDS_REVIEW,
        notes=f"needs a human review\n{transcript}",
    )


def grade(eval_: Eval, trial: Trial) -> Verdict:
    """Grade one trial with the grader the eval declares."""
    if eval_.grader == "model":
        return model_grade(eval_, trial)
    if eval_.grader == "human":
        return human_grade(eval_, trial)
    return code_grade(eval_, trial)
