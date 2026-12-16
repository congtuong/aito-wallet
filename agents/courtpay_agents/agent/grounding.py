"""Turn-level grounding enforcement.

The prompt already tells the model to call a tool before quoting anything.
It still answered a two-module question with "0 VND" and "the feature is
not supported" without calling a single tool, so the rule is enforced in
code: a turn that ran no tool may not ship figures or availability claims.

Only those two shapes are rewritten. A clarifying question ("Bạn muốn
chuyển cho ai?") also runs without a tool and is legitimate, so it passes.
The single numeric exception is a write-confirmation preview: a module with
a write tool asking the user to confirm a draft may quote the draft values
(amount, phone, time) the user supplied. Read-only turns and ordinary data
answers still require a tool.
"""

from __future__ import annotations

import re
from typing import Any

from courtpay_agents.agent.routing import READ_ONLY_TOOLS, is_write_preview

NO_DATA_MESSAGE = (
    "Mình chưa tra được dữ liệu nên không thể trả lời số liệu này. "
    "Bạn thử lại giúp mình nhé."
)

# A figure: a digit run, with separators/dots as `1.700.000` or `1,700,000`.
_FIGURE = re.compile(r"\d")
# Availability claims the model made up in the failing turn.
_UNAVAILABLE = re.compile(
    r"(chưa|không)\s+(được\s+)?(hỗ\s+trợ|triển\s+khai|có\s+(chức\s+năng|tính\s+năng))",
    re.IGNORECASE,
)
_READ_ONLY = frozenset(READ_ONLY_TOOLS)


def claims_data_without_tool(content: str | None) -> bool:
    """True when the text states a figure or an availability claim."""
    if not content:
        return False
    return bool(_FIGURE.search(content) or _UNAVAILABLE.search(content))


def _tool_names(run_output: Any) -> list[str]:
    """Names of the tools this turn executed.

    Agno records them as ``ToolExecution`` objects on a run and as plain
    dicts in serialized output; reading only one of the two made a grounded
    turn look ungrounded.
    """
    names: list[str] = []
    for entry in getattr(run_output, "tools", None) or []:
        name = (
            entry.get("tool_name")
            if isinstance(entry, dict)
            else getattr(entry, "tool_name", None)
        )
        if name:
            names.append(str(name))
    return names


def _is_draft_confirmation(content: str, route_tools: tuple[str, ...]) -> bool:
    """True only for a write preview that asks the user to confirm a draft."""
    if not content:
        return False
    if not any(name not in _READ_ONLY for name in route_tools):
        return False
    if _UNAVAILABLE.search(content):
        return False
    return is_write_preview(content)


def exposed_tool_names(agent: Any) -> tuple[str, ...]:
    """Tool names exposed on the agent for this turn.

    Used by stream consumers (Telegram, AG-UI) that enforce the same
    grounding rule the post hook applies to non-streaming runs.
    """
    tools = getattr(agent, "tools", None) or []
    if not isinstance(tools, (list, tuple)):
        return ()
    names: list[str] = []
    for tool in tools:
        include = getattr(tool, "include_tools", None)
        if include:
            names.extend(str(name) for name in include)
            continue
        tool_name = getattr(tool, "name", None)
        if isinstance(tool_name, str) and tool_name:
            names.append(tool_name)
    return tuple(dict.fromkeys(names))


def apply_grounding(
    content: str | None,
    executed_tool_names: list[str] | tuple[str, ...] | None,
    route_tools: tuple[str, ...],
) -> str:
    """Return the content a turn may ship, replacing ungrounded claims.

    Streaming transports call this before sending/persisting the final
    answer because Agno runs post hooks only after the content events were
    yielded to the consumer.
    """
    text = content or ""
    if not route_tools:
        return text
    if executed_tool_names:
        return text
    if not claims_data_without_tool(text):
        return text
    if text and _FIGURE.search(text) and _is_draft_confirmation(text, route_tools):
        return text
    return NO_DATA_MESSAGE


def tools_required_guard(route_tools: tuple[str, ...]):
    """Build the post hook for one turn.

    ``route_tools`` is the tool set the router exposed. An empty set means the
    turn was not a data question, so nothing is enforced.
    """

    def guard(run_output: Any) -> None:
        if not route_tools:
            return
        if _tool_names(run_output):
            return
        content = getattr(run_output, "content", None)
        run_output.content = apply_grounding(content, None, route_tools)

    return guard
