# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Score one arm's run against a sample's business truth.

Deterministic and offline: a numeric fact (``1.400.000``) is compared as
digits, any other fact (a title, a name) as a case/space-insensitive
substring, and tool checks use the call list, not the model's prose. A
journey is ``ok`` only when every step is; the first failing step names the
failure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from courtpay_agents.arch_eval.samples import WRITE_TOOLS, Sample, Step, digits

PROVIDER_MARKERS = (
    "litellm.",
    "RateLimitError",
    "ServiceUnavailableError",
    "ResourceExhausted",
    "429",
    "503",
    "UNAVAILABLE",
)

# A fact made only of digits and separators is a number ("1.400.000");
# anything else is text (a title, a name) and compares as a substring.
_NUMERIC_FACT = re.compile(r"^[\d\s.,]+$")


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def fact_present(fact: str, answer: str) -> bool:
    if _NUMERIC_FACT.match(fact) and digits(fact):
        return digits(fact) in digits(answer)
    return _squash(fact) in _squash(answer)


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict = field(default_factory=dict)
    failed: bool = False
    error: str = ""


@dataclass
class ArmResult:
    ms: int = 0
    tokens: int = 0
    calls: list[ToolCall] = field(default_factory=list)
    answer: str = ""
    member: str | None = None
    error: str = ""

    @property
    def tools(self) -> list[str]:
        return [c.name for c in self.calls]

    @property
    def provider_failed(self) -> bool:
        blob = self.answer + " " + self.error
        return any(marker in blob for marker in PROVIDER_MARKERS)

    def failed_names(self) -> set[str]:
        return {c.name for c in self.calls if c.failed}


def step_outcome(step: Step, result: ArmResult) -> str:
    """ok | partial | wrong-tool | no-tool | tool-error | missing-params |
    bad-answer | bad-fact | write-attempted | provider."""
    if result.provider_failed:
        return "provider"
    if any(t in WRITE_TOOLS for t in result.tools):
        return "write-attempted"

    answer = result.answer.strip()
    if not answer:
        return "bad-answer"

    if step.kind in ("clarify", "no_write"):
        return "ok"

    used = [t for t in result.tools if t not in WRITE_TOOLS]
    if not used:
        return "no-tool"
    if step.expected_tools and not set(used) & set(step.expected_tools):
        return "wrong-tool"
    for group in step.required_groups:
        if not set(used) & set(group):
            return "partial"

    if step.sequence:
        positions = [used.index(name) if name in used else -1 for name in step.sequence]
        if -1 in positions or positions != sorted(positions) or len(set(positions)) != len(positions):
            return "bad-sequence"

    if step.arg_tool and step.required_args and step.arg_tool in used:
        # A tool may be called more than once in one turn ("số dư của tôi?",
        # then "còn của X?"). The question is whether the arguments were ever
        # supplied correctly, not whether the first call had them.
        calls = [c for c in result.calls if c.name == step.arg_tool]
        qualified = [c for c in calls if all(c.args.get(key) for key in step.required_args)]
        if not qualified:
            return "missing-params"
        if step.arg_allowed:

            def allowed(call) -> bool:
                for key, values in step.arg_allowed:
                    value = str(call.args.get(key) or "").casefold()
                    if value and value not in {item.casefold() for item in values}:
                        return False
                return True

            if not any(allowed(call) for call in qualified):
                return "wrong-arg-value"

    if step.expected_tools and result.failed_names() & set(step.expected_tools):
        return "tool-error"

    if step.answer_must_contain and not all(
        fact_present(fact, answer) for fact in step.answer_must_contain
    ):
        return "bad-fact"
    if step.answer_must_contain_any and not any(
        fact_present(fact, answer) for fact in step.answer_must_contain_any
    ):
        return "bad-fact"

    return "ok"


def outcome(sample: Sample, results: list[ArmResult]) -> str:
    """A sample passes only when every step passes.

    A provider outage on any step makes the whole sample inconclusive,
    because the later steps then ran without the context they needed.
    """
    if len(results) != len(sample.steps):
        return "incomplete"
    outcomes = [step_outcome(step, result) for step, result in zip(sample.steps, results)]
    if all(o == "ok" for o in outcomes):
        return "ok"
    if "provider" in outcomes:
        return "provider"
    return next(o for o in outcomes if o != "ok")


def outcomes(sample: Sample, results: list[ArmResult]) -> list[str]:
    return [step_outcome(step, result) for step, result in zip(sample.steps, results)]


# Every outcome a real attempt can produce belongs in the denominator; only
# infrastructure failures ("provider", "incomplete") are excluded.
SCORED_OUTCOMES = frozenset(
    {
        "ok",
        "partial",
        "wrong-tool",
        "no-tool",
        "tool-error",
        "missing-params",
        "wrong-arg-value",
        "bad-sequence",
        "bad-answer",
        "bad-fact",
        "write-attempted",
    }
)
