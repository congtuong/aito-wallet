"""The model grader: an LLM rubric for open-ended answers.

Opt-in per eval. The verdict is advisory, never a hard gate.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from harness.spec import Eval, Turn
from harness.verdicts import FAIL, NEEDS_REVIEW, PASS, Failure, Trial, Verdict

# Keep the logger name of the module this code was split out of, so the
# log records are unchanged.
_log = logging.getLogger("harness.graders")


# ---------- model grader ----------

_MODEL_RUBRIC = """You grade one turn of a Vietnamese badminton-expense assistant.

The turn:
  user said: {user_msg}
  the assistant called: {tools}
  the assistant answered: {answer}

Judge the answer against this rubric:
{rubric}

Answer with JSON only: {{"verdict": "pass" | "fail", "reason": "<one sentence>"}}
"""


def model_grade(eval_: Eval, trial: Trial) -> Verdict:
    """Grade with an LLM rubric. The verdict is advisory, never a hard gate."""
    from courtpay_agents.config import settings

    rubric = eval_.rubric or "The answer must be correct, in Vietnamese, and free of invented data."
    verdicts, reasons, error = _model_turn_results(eval_, trial, rubric, settings)
    if error is not None:
        return error
    return _model_verdict(eval_.id, verdicts, reasons)


def _model_prompt(turn: Turn, trial: Trial, index: int, rubric: str) -> str:
    """The rubric prompt for one turn of a trial."""
    answer = trial.answers[index] if index < len(trial.answers) else ""
    tools = trial.tools_per_turn[index] if index < len(trial.tools_per_turn) else []
    return _MODEL_RUBRIC.format(
        user_msg=turn.user_msg,
        tools=", ".join(tools) or "(none)",
        answer=answer or "(no answer)",
        rubric=rubric,
    )


def _model_turn_results(
    eval_: Eval,
    trial: Trial,
    rubric: str,
    settings: Any,
) -> tuple[list[str], list[str], Verdict | None]:
    """Ask the model about every turn of a trial.

    Returns the per-turn verdicts, the per-turn reasons and, when the model
    could not be reached, the verdict that reports it.
    """
    reasons: list[str] = []
    verdicts: list[str] = []

    for index, turn in enumerate(eval_.turns):
        prompt = _model_prompt(turn, trial, index, rubric)
        try:
            verdict, reason = _ask_model(prompt, settings)
        except Exception as exc:  # noqa: BLE001
            _log.warning("model grader failed for %s turn %s: %s", eval_.id, index, exc)
            return [], [], Verdict(
                eval_id=eval_.id,
                status=NEEDS_REVIEW,
                failures=[
                    Failure(
                        kind="grader_error",
                        detail=f"model grader could not run: {exc}",
                        turn_index=index,
                    )
                ],
            )
        verdicts.append(verdict)
        if reason:
            reasons.append(f"turn #{index}: {reason}")

    return verdicts, reasons, None


def _model_verdict(eval_id: str, verdicts: list[str], reasons: list[str]) -> Verdict:
    """The verdict of a model-graded trial."""
    failed = [v for v in verdicts if v != "pass"]
    return Verdict(
        eval_id=eval_id,
        status=FAIL if failed else PASS,
        failures=[
            Failure(kind="model_grader", detail=r, turn_index=None) for r in reasons
        ]
        if failed
        else [],
        notes="; ".join(reasons),
    )


def _ask_model(prompt: str, settings: Any) -> tuple[str, str]:
    """Ask the configured model for a JSON verdict."""
    import litellm

    model = settings.LLM_MODEL
    provider = settings.LLM_PROVIDER
    if provider == "azure":
        model = f"azure/{model}"

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }
    if provider == "azure":
        kwargs["api_base"] = settings.AZURE_OPENAI_ENDPOINT
        kwargs["api_key"] = settings.AZURE_OPENAI_API_KEY
        kwargs["api_version"] = settings.AZURE_OPENAI_API_VERSION
    else:
        kwargs["api_key"] = settings.AZURE_OPENAI_API_KEY

    response = litellm.completion(**kwargs)
    content = response.choices[0].message.content or "{}"
    match = re.search(r"\{.*\}", content, re.DOTALL)
    data = json.loads(match.group(0) if match else content)
    return str(data.get("verdict", "fail")).lower(), str(data.get("reason", ""))
