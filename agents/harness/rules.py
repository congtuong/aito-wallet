"""Static check: do the skill rules still match the tools?

The module skills tell the model how to call the MCP tools, in prose:
`bulk_create_net_settlements(scope="self")`. When a tool's parameters
change and the prose does not, the model calls a tool with a parameter
that does not exist and the call fails — a silent product bug that no
behavioural eval catches until the flow runs.

This check reads the skill files and compares every tool call they
mention with the tool catalogue of the live MCP server:

- a tool the server does not offer;
- a parameter the tool does not have.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent.parent / "courtpay_agents" / "agent" / "skills"
MCP_TOOLS_DIR = (
    Path(__file__).resolve().parents[2]
    / "mcp"
    / "courtpay_mcp"
    / "tools"
)

# `tool_name(` or `tool_name(param=` in the prose.
_CALL_PATTERN = re.compile(r"`?([a-z][a-z0-9_]{3,})\(([a-z0-9_,\s=\"'\.]*)\)?")

# The prefixes a name has to have to look like a tool call of this product.
TOOL_NAME_PREFIXES = (
    "get_", "list_", "create_", "update_", "delete_",
    "close_", "cancel_", "confirm_", "settle_", "add_",
    "remove_", "approve_", "reject_", "request_",
    "generate_", "bulk_", "execute_", "toggle_",
    "reopen_", "validate_", "event_", "mark_",
)


@dataclass
class RuleIssue:
    """One drift between a skill file and the tool catalogue."""

    kind: str  # unknown_tool | unknown_parameter
    skill: str
    tool: str
    detail: str
    line: int = 0


def _iter_calls(text: str):
    """Yield (tool, params, line) for every tool call mentioned in the text."""
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _CALL_PATTERN.finditer(line):
            tool = match.group(1)
            raw_params = match.group(2) or ""
            params = [
                part.split("=")[0].strip()
                for part in raw_params.split(",")
                if "=" in part
            ]
            yield tool, params, number


def _is_mcp_tool_decorator(node: ast.expr) -> bool:
    """True for ``@mcp.tool()``, ``@mcp.tool``, and ``@mcp_tool`` decorators."""
    target = node.func if isinstance(node, ast.Call) else node
    if isinstance(target, ast.Name):
        return target.id == "mcp_tool"
    return isinstance(target, ast.Attribute) and target.attr == "tool"


def load_mcp_tool_schemas(tools_dir: Path | None = None) -> dict[str, tuple[str, ...]]:
    """Extract the registered MCP tool parameter names from source, offline.

    The harness used to keep a hand-written copy of this table; it drifted
    from the real signatures (for example, ``update_member`` takes
    ``member_identifier``, not ``member_id``). Reading the register files
    with ``ast`` keeps the check truthful without starting the MCP server.
    """
    directory = tools_dir or MCP_TOOLS_DIR
    schemas: dict[str, tuple[str, ...]] = {}
    for path in sorted(directory.glob("_register_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not any(_is_mcp_tool_decorator(item) for item in node.decorator_list):
                continue
            args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
            schemas[node.name] = tuple(arg.arg for arg in args)
    return schemas


def check_rules(
    schemas: dict[str, tuple[str, ...]],
    skills_dir: Path | None = None,
) -> list[RuleIssue]:
    """Compare the skill files with the tool catalogue."""
    directory = skills_dir or SKILLS_DIR
    issues: list[RuleIssue] = []
    skill_files = sorted(directory.glob("*/SKILL.md")) + sorted(directory.glob("SKILL.md"))
    for skill_file in skill_files:
        text = skill_file.read_text(encoding="utf-8")
        for tool, params, line in _iter_calls(text):
            issues.extend(_check_call(skill_file, tool, params, line, schemas))
    return issues


def _check_call(
    skill_file: Path,
    tool: str,
    params: list[str],
    line: int,
    schemas: dict[str, tuple[str, ...]],
) -> list[RuleIssue]:
    """The issues of one tool call mentioned in a skill file."""
    if tool not in schemas:
        # Only complain about names that look like a tool call of
        # this product; skip prose words.
        if _looks_like_tool(tool):
            return [
                RuleIssue(
                    kind="unknown_tool",
                    skill=skill_file.parent.name,
                    tool=tool,
                    detail=f"the MCP server does not offer {tool!r}",
                    line=line,
                )
            ]
        return []
    return _check_params(skill_file, tool, params, line, schemas[tool])


def _check_params(
    skill_file: Path,
    tool: str,
    params: list[str],
    line: int,
    known: tuple[str, ...],
) -> list[RuleIssue]:
    """The issues of the parameters of one tool call."""
    issues: list[RuleIssue] = []
    for param in params:
        if param and param not in known:
            issues.append(
                RuleIssue(
                    kind="unknown_parameter",
                    skill=skill_file.parent.name,
                    tool=tool,
                    detail=(
                        f"{tool}() has no parameter {param!r} "
                        f"(it has: {', '.join(known) or 'none'})"
                    ),
                    line=line,
                )
            )
    return issues


def _looks_like_tool(tool: str) -> bool:
    """Whether a name looks like a tool call of this product."""
    return tool.startswith(TOOL_NAME_PREFIXES)
