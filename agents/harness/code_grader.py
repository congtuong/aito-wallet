"""The deterministic code grader.

Checks the tool trace, the answer and the latency against the eval's
expectations. This is the default grader and the one that guards the
product.
"""
from __future__ import annotations

import re
from typing import Any, TypeVar

from harness.spec import Eval, Turn
from harness.verdicts import FAIL, PASS, Failure, Trial, Verdict

_T = TypeVar("_T")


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
    return _args_as_dict(getattr(call, "args", None))


def _args_as_dict(args: Any) -> dict[str, Any]:
    """The args attribute of a tool call, as a plain dict."""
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


def _turn_slice(
    index: int,
    tools_per_turn: list[list[str]],
    answers: list[str],
    durations: list[float],
    errors: list[str | None],
) -> tuple[list[str], str, float, str | None]:
    """The recorded data of one turn, with the out-of-range defaults."""
    tools = tools_per_turn[index] if index < len(tools_per_turn) else []
    answer = answers[index] if index < len(answers) else ""
    duration = durations[index] if index < len(durations) else 0.0
    error = errors[index] if index < len(errors) else None
    return tools, answer, duration, error


def _runtime_error_failures(index: int, error: str | None) -> list[Failure]:
    """The runtime error of one turn, if any."""
    if not error:
        return []
    return [
        Failure(
            kind="runtime_error",
            detail=f"turn #{index}: {error}",
            turn_index=index,
        )
    ]


def _forbidden_tool_failures(index: int, turn: Turn, tools: list[str]) -> list[Failure]:
    """The tools one turn was not allowed to call."""
    failures: list[Failure] = []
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
    return failures


def _answer_failures(index: int, turn: Turn, answer: str) -> list[Failure]:
    """The answer expectations of one turn."""
    failures = _missing_answer_failures(index, turn, answer)
    failures.extend(_forbidden_answer_failures(index, turn, answer))
    return failures


def _missing_answer_failures(index: int, turn: Turn, answer: str) -> list[Failure]:
    """The phrases the answer of one turn has to mention."""
    failures: list[Failure] = []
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
    return failures


def _forbidden_answer_failures(index: int, turn: Turn, answer: str) -> list[Failure]:
    """The phrases the answer of one turn must not mention."""
    failures: list[Failure] = []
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
    return failures


def _latency_failures(index: int, turn: Turn, duration: float) -> list[Failure]:
    """The latency budget of one turn."""
    if turn.max_seconds is not None and duration > turn.max_seconds:
        return [
            Failure(
                kind="latency_budget",
                detail=(
                    f"turn #{index}: took {duration:.2f}s, budget is {turn.max_seconds:.2f}s"
                ),
                turn_index=index,
            )
        ]
    return []


def _missing_tool_failures(
    index: int,
    turn: Turn,
    eval_id: str,
    actual_tools: list[str],
    all_tools: set[str],
) -> list[Failure]:
    """The tools one turn required but that were never called."""
    failures: list[Failure] = []
    for required in turn.must_call:
        if required not in all_tools:
            failures.append(
                Failure(
                    kind="missing_tool",
                    tool=required,
                    detail=(
                        f"eval {eval_id!r}: required tool {required!r} was never called. "
                        f"actual={actual_tools}"
                    ),
                    turn_index=index,
                )
            )
    return failures


def _missing_any_tool_failures(
    index: int,
    turn: Turn,
    eval_id: str,
    actual_tools: list[str],
    all_tools: set[str],
) -> list[Failure]:
    """The "one of these tools" expectation of one turn."""
    if not turn.must_call_any:
        return []
    if any(candidate in all_tools for candidate in turn.must_call_any):
        return []
    return [
        Failure(
            kind="missing_any_tool",
            tool="|".join(turn.must_call_any),
            detail=(
                f"eval {eval_id!r}: none of {turn.must_call_any} was called. "
                f"actual={actual_tools}"
            ),
            turn_index=index,
        )
    ]


def _missing_arg_failures(
    index: int,
    turn: Turn,
    args_per_turn: list[list[dict[str, Any]]],
) -> list[Failure]:
    """The required tool arguments of one turn."""
    failures: list[Failure] = []
    for tool_name, arg_spec in turn.must_have_args.items():
        calls = args_per_turn[index] if index < len(args_per_turn) else []
        for call in calls:
            if call.get("__tool__") != tool_name:
                continue
            failures.extend(_arg_spec_failures(index, tool_name, call, arg_spec))
    return failures


def _arg_spec_failures(
    index: int,
    tool_name: str,
    call: dict[str, Any],
    arg_spec: dict[str, Any],
) -> list[Failure]:
    """The arguments of one tool call that do not match the expectation."""
    failures: list[Failure] = []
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
    return failures


def _wrong_order_failures(
    index: int,
    turn: Turn,
    tools_per_turn: list[list[str]],
) -> list[Failure]:
    """The required call order of one turn."""
    if not turn.must_call_in_order or len(turn.must_call) <= 1:
        return []
    names = tools_per_turn[index] if index < len(tools_per_turn) else []
    if not _order_violated(names, turn.must_call):
        return []
    return [
        Failure(
            kind="wrong_order",
            tool=",".join(turn.must_call),
            detail=(
                f"turn #{index}: required order {turn.must_call!r} violated. "
                f"actual={names}"
            ),
            turn_index=index,
        )
    ]


def _order_violated(names: list[str], must_call: list[str]) -> bool:
    """Whether the required tools were called, but not in the required order."""
    positions = [names.index(n) for n in must_call if n in names]
    if len(positions) != len(must_call):
        return False
    return positions != sorted(positions)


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
    args_per_turn = _as_list(args_per_turn)
    answers = _as_list(answers)
    durations = _as_list(durations)
    errors = _as_list(errors)
    failures: list[Failure] = []

    for index, turn in enumerate(eval_.turns):
        tools, answer, duration, error = _turn_slice(
            index, tools_per_turn, answers, durations, errors
        )
        failures.extend(_turn_failures(index, turn, tools, answer, duration, error))

    # Tool expectations are aggregated over the whole eval: the assistant
    # may carry a call over a turn boundary.
    all_tools, actual_tools = _aggregate_tools(tools_per_turn)
    for index, turn in enumerate(eval_.turns):
        failures.extend(
            _eval_tool_failures(
                index,
                turn,
                eval_.id,
                actual_tools,
                all_tools,
                args_per_turn,
                tools_per_turn,
            )
        )

    return failures


def _as_list(value: list[_T] | None) -> list[_T]:
    """An optional list argument, with the empty list as its default."""
    return value or []


def _turn_failures(
    index: int,
    turn: Turn,
    tools: list[str],
    answer: str,
    duration: float,
    error: str | None,
) -> list[Failure]:
    """The failures of one turn, from the data recorded for that turn."""
    failures: list[Failure] = []
    failures.extend(_runtime_error_failures(index, error))
    failures.extend(_forbidden_tool_failures(index, turn, tools))
    failures.extend(_answer_failures(index, turn, answer))
    failures.extend(_latency_failures(index, turn, duration))
    return failures


def _aggregate_tools(
    tools_per_turn: list[list[str]],
) -> tuple[set[str], list[str]]:
    """The tools called over the whole eval: as a set and as an ordered list."""
    all_tools = {tool for turn in tools_per_turn for tool in turn}
    actual_tools = [t for turn in tools_per_turn for t in turn]
    return all_tools, actual_tools


def _eval_tool_failures(
    index: int,
    turn: Turn,
    eval_id: str,
    actual_tools: list[str],
    all_tools: set[str],
    args_per_turn: list[list[dict[str, Any]]],
    tools_per_turn: list[list[str]],
) -> list[Failure]:
    """The tool expectations of one turn, checked over the whole eval."""
    failures: list[Failure] = []
    failures.extend(
        _missing_tool_failures(index, turn, eval_id, actual_tools, all_tools)
    )
    failures.extend(
        _missing_any_tool_failures(index, turn, eval_id, actual_tools, all_tools)
    )
    failures.extend(_missing_arg_failures(index, turn, args_per_turn))
    failures.extend(_wrong_order_failures(index, turn, tools_per_turn))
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
        calls = _trace_calls(trace, eval_.id, index)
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


def _trace_calls(trace: dict, eval_id: str, index: int) -> list[Any]:
    """The tool calls the trace records for one turn."""
    key_multi = f"{eval_id}/{index}"
    if key_multi in trace:
        return trace[key_multi]
    if eval_id in trace and index == 0 and not _has_turn_keys(trace, eval_id):
        return trace[eval_id]
    return []


def _has_turn_keys(trace: dict, eval_id: str) -> bool:
    """Whether the trace keys any turn of the eval by turn index."""
    return any(k.startswith(f"{eval_id}/") for k in trace)
