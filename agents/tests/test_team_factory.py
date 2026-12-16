# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Team factory contracts: member coverage, allowlist narrowing, fail-closed tools."""

from __future__ import annotations

import asyncio

import pytest

from courtpay_agents.agent.routing import READ_ONLY_TOOLS, module_tools
from courtpay_agents.agent.team_factory import (
    MEMBER_ROLES,
    _tools_for,
    member_tools_for,
)


def test_every_role_has_a_module_with_tools() -> None:
    by_module = module_tools()
    assert set(MEMBER_ROLES) <= set(by_module)
    for module in MEMBER_ROLES:
        assert by_module[module], f"{module} declares no tools"


def test_allowlist_narrows_and_never_widens() -> None:
    allowed = frozenset(READ_ONLY_TOOLS)
    for module in MEMBER_ROLES:
        tools = member_tools_for(module, allowed)
        assert set(tools) <= allowed
        assert set(tools) <= set(module_tools()[module])


def test_empty_allowlist_yields_no_member_tools() -> None:
    for module in MEMBER_ROLES:
        assert member_tools_for(module, frozenset()) == ()


def test_tools_for_fails_closed_on_unknown_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _nothing_offered(names, *args, **kwargs):
        return [], list(names)

    monkeypatch.setattr(
        "courtpay_agents.agent.team_factory.resolve_tool_list_async",
        _nothing_offered,
    )

    params = _params()
    with pytest.raises(RuntimeError, match="no MCP tool matched"):
        asyncio.run(_tools_for(("definitely_not_a_tool",), params))


def test_tools_for_keeps_only_the_requested_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _offered(names, *args, **kwargs):
        return ["get_balance"], ["list_members"]

    monkeypatch.setattr(
        "courtpay_agents.agent.team_factory.resolve_tool_list_async",
        _offered,
    )

    tools = asyncio.run(_tools_for(("get_balance", "list_members"), _params()))
    assert tools.include_tools == ["get_balance"]


def _params():
    from courtpay_agents.agent.team_factory import _mcp_params

    return _mcp_params(
        "00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000002"
    )
