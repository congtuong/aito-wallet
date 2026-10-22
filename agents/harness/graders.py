"""Graders: how a trial becomes a verdict.

Three graders, following the eval-harness skill:

- **code** — deterministic checks on the tool trace, the answer and the
  latency. This is the default and the one that guards the product.
- **model** — an LLM rubric for open-ended answers ("did it explain the
  settlement the way a human expects?"). Opt-in per eval.
- **human** — flags the trial for review instead of deciding it.

A trial is one run of one eval against the live agent. The result is
`pass`, `fail` or `needs_review` plus the list of failures.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from harness.spec import Eval, Turn

_log = logging.getLogger(__name__)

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


# ---------- code grader ----------

def _tool_name(t: Any) -> str:
    """The name of a tool call (plain string or a tool object)."""
    if isinstance(t, str):
        return t
    return getattr(t, "tool_name", None) or "?"


def _call_args(call: Any) -> dict[str, Any]:
    """The arguments of a tool call, as a plain dict."""
    if isinstance(call, str):
        return {}
    args = getattr(call, "args", None)
    if isinstance(args, dict):
        return dict(args)
    if args is None:
        return {}
    if hasattr(args, "__dict__"):
        return {k: v for k, v in vars(args).items() if not k.startswith("_")}
    return {}


def _args_lookup(args: Any, key: str) -> Any:
    if args is None:
        return None
    if isinstance(args, dict):
        return args.get(key)
    return getattr(args, key, None)


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def code_grade(eval_: Eval, trial: Trial) -> Verdict:
    """Deterministic grading of a trial against the eval's expectations."""
    failures = check_expectations(
        eval_,
        tools_per_turn=trial.tools_per_turn,
        args_per_turn=trial.tool_args_per_turn,
        answers=trial.answers,
        durations=trial.durations,
        errors=trial.errors,
    )
    return Verdict(
        eval_id=eval_.id,
        status=FAIL if failures else PASS,
        failures=failures,
    )


def check_expectations(
    eval_: Eval,
    *,
    tools_per_turn: list[list[str]],
    args_per_turn: list[list[dict[str, Any]]] | None = None,
    answers: list[str] | None = None,
    durations: list[float] | None = None,
    errors: list[str | None] | None = None,
) -> list[Failure]:
    """The deterministic checks, over plain data.

    `code_grade` and the compatibility `assert_trace` share this, so the
    harness and the old scenario runner never drift apart.
    """
    args_per_turn = args_per_turn or []
    answers = answers or []
    durations = durations or []
    errors = errors or []
    failures: list[Failure] = []

    for index, turn in enumerate(eval_.turns):
        tools = tools_per_turn[index] if index < len(tools_per_turn) else []
        answer = answers[index] if index < len(answers) else ""
        duration = durations[index] if index < len(durations) else 0.0
        error = errors[index] if index < len(errors) else None

        if error:
            failures.append(
                Failure(
                    kind="runtime_error",
                    detail=f"turn #{index}: {error}",
                    turn_index=index,
                )
            )

        for banned in turn.forbid:
            if banned in tools:
                failures.append(
                    Failure(
                        kind="forbidden_tool",
                        tool=banned,
                        detail=f"turn #{index}: forbidden tool {banned!r} was called. actual={tools}",
                        turn_index=index,
                    )
                )

        if turn.answer_must_contain:
            haystack = _normalise(answer)
            for needle in turn.answer_must_contain:
                if _normalise(needle) not in haystack:
                    failures.append(
                        Failure(
                            kind="missing_answer",
                            detail=(
                                f"turn #{index}: answer does not mention {needle!r}. "
                                f"answer={answer[:160]!r}"
                            ),
                            turn_index=index,
                        )
                    )
        if turn.answer_must_not_contain:
            haystack = _normalise(answer)
            for needle in turn.answer_must_not_contain:
                if _normalise(needle) in haystack:
                    failures.append(
                        Failure(
                            kind="forbidden_answer",
                            detail=(
                                f"turn #{index}: answer must not mention {needle!r}. "
                                f"answer={answer[:160]!r}"
                            ),
                            turn_index=index,
                        )
                    )

        if turn.max_seconds is not None and duration > turn.max_seconds:
            failures.append(
                Failure(
                    kind="latency_budget",
                    detail=(
                        f"turn #{index}: took {duration:.2f}s, budget is {turn.max_seconds:.2f}s"
                    ),
                    turn_index=index,
                )
            )

    # Tool expectations are aggregated over the whole eval: the assistant
    # may carry a call over a turn boundary.
    all_tools = {tool for turn in tools_per_turn for tool in turn}
    for index, turn in enumerate(eval_.turns):
        for required in turn.must_call:
            if required not in all_tools:
                failures.append(
                    Failure(
                        kind="missing_tool",
                        tool=required,
                        detail=(
                            f"eval {eval_.id!r}: required tool {required!r} was never called. "
                            f"actual={[t for turn in tools_per_turn for t in turn]}"
                        ),
                        turn_index=index,
                    )
                )
        if turn.must_call_any:
            if not any(candidate in all_tools for candidate in turn.must_call_any):
                failures.append(
                    Failure(
                        kind="missing_any_tool",
                        tool="|".join(turn.must_call_any),
                        detail=(
                            f"eval {eval_.id!r}: none of {turn.must_call_any} was called. "
                            f"actual={[t for turn in tools_per_turn for t in turn]}"
                        ),
                        turn_index=index,
                    )
                )
        for tool_name, arg_spec in turn.must_have_args.items():
            calls = args_per_turn[index] if index < len(args_per_turn) else []
            for call in calls:
                if call.get("__tool__") != tool_name:
                    continue
                for arg_key, expected in arg_spec.items():
                    actual = call.get(arg_key)
                    if actual != expected:
                        failures.append(
                            Failure(
                                kind="missing_arg",
                                tool=tool_name,
                                detail=(
                                    f"turn #{index}: {tool_name}({arg_key}={actual!r}) "
                                    f"!= expected {expected!r}"
                                ),
                                turn_index=index,
                            )
                        )

        if turn.must_call_in_order and len(turn.must_call) > 1:
            names = tools_per_turn[index] if index < len(tools_per_turn) else []
            positions = [names.index(n) for n in turn.must_call if n in names]
            if len(positions) == len(turn.must_call) and positions != sorted(positions):
                failures.append(
                    Failure(
                        kind="wrong_order",
                        tool=",".join(turn.must_call),
                        detail=(
                            f"turn #{index}: required order {turn.must_call!r} violated. "
                            f"actual={names}"
                        ),
                        turn_index=index,
                    )
                )

    return failures


def assert_trace(trace: dict, eval_: Eval) -> list[Failure]:
    """Check a raw trace against an eval.

    The trace is ``{eval_id: [tool, ...]}`` or
    ``{eval_id/turn_index: [tool, ...]}``. A tool is a name or an object
    with ``tool_name`` and ``args``. This is the entry point the old
    scenario runner used; it shares the checks with `code_grade`.
    """
    tools_per_turn: list[list[str]] = []
    args_per_turn: list[list[dict[str, Any]]] = []

    for index in range(len(eval_.turns)):
        key_multi = f"{eval_.id}/{index}"
        key_single = eval_.id
        if key_multi in trace:
            calls = trace[key_multi]
        elif key_single in trace and index == 0 and not any(
            k.startswith(f"{eval_.id}/") for k in trace
        ):
            calls = trace[key_single]
        else:
            tools_per_turn.append([])
            args_per_turn.append([])
            continue
        names: list[str] = []
        args: list[dict[str, Any]] = []
        for call in calls:
            name = _tool_name(call)
            names.append(name)
            args.append({"__tool__": name, **_call_args(call)})
        tools_per_turn.append(names)
        args_per_turn.append(args)

    return check_expectations(
        eval_,
        tools_per_turn=tools_per_turn,
        args_per_turn=args_per_turn,
    )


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
    from app.config import settings

    rubric = eval_.rubric or "The answer must be correct, in Vietnamese, and free of invented data."
    reasons: list[str] = []
    verdicts: list[str] = []

    for index, turn in enumerate(eval_.turns):
        answer = trial.answers[index] if index < len(trial.answers) else ""
        tools = trial.tools_per_turn[index] if index < len(trial.tools_per_turn) else []
        prompt = _MODEL_RUBRIC.format(
            user_msg=turn.user_msg,
            tools=", ".join(tools) or "(none)",
            answer=answer or "(no answer)",
            rubric=rubric,
        )
        try:
            verdict, reason = _ask_model(prompt, settings)
        except Exception as exc:  # noqa: BLE001
            _log.warning("model grader failed for %s turn %s: %s", eval_.id, index, exc)
            return Verdict(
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

    failed = [v for v in verdicts if v != "pass"]
    return Verdict(
        eval_id=eval_.id,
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
