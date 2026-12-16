# ruff: noqa: EXE002 (the NTFS mount reports every file as executable)
"""The MCP tool allowlist must fail closed and never widen to every tool."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from courtpay_agents.agent import factory
from courtpay_agents.agent.tools import mcp_catalog


def _route(*tools: str) -> SimpleNamespace:
    return SimpleNamespace(tools=tools)


def _install_catalogue(
    monkeypatch: pytest.MonkeyPatch,
    catalogue: dict[str, tuple[str, ...]],
) -> MagicMock:
    """Patch the real resolver's catalogue fetch and the Agno MCPTools constructor."""
    async def _fetch() -> dict[str, tuple[str, ...]]:
        return catalogue

    monkeypatch.setattr(mcp_catalog, "fetch_tool_schemas", _fetch)
    mcp_cls = MagicMock()
    monkeypatch.setattr(factory, "MCPTools", mcp_cls)
    return mcp_cls


def test_build_mcp_tools_fails_closed_when_no_route_tool_is_offered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A non-empty catalogue with only unrelated tools must still fail closed."""
    mcp_cls = _install_catalogue(
        monkeypatch,
        {"create_expense": ("title", "total_amount")},
    )

    with pytest.raises(RuntimeError, match="no MCP tool matched"):
        asyncio.run(
            factory._build_mcp_tools(_route("get_balance"), MagicMock())
        )

    # Never construct MCPTools with include_tools=None (all 57 tools).
    mcp_cls.assert_not_called()


def test_build_mcp_tools_fails_closed_for_empty_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mcp_cls = _install_catalogue(
        monkeypatch,
        {"get_balance": ("name",)},
    )

    with pytest.raises(RuntimeError, match="no MCP tool matched"):
        asyncio.run(factory._build_mcp_tools(_route(), MagicMock()))

    mcp_cls.assert_not_called()


def test_build_mcp_tools_passes_only_the_matched_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unrelated write tools in the catalogue never leak into include_tools."""
    mcp_cls = _install_catalogue(
        monkeypatch,
        {
            "get_balance": ("name",),
            "create_expense": ("title", "total_amount"),
        },
    )

    asyncio.run(
        factory._build_mcp_tools(
            _route("get_balance", "missing_tool"),
            MagicMock(),
        )
    )

    mcp_cls.assert_called_once()
    call_kwargs = mcp_cls.call_args.kwargs
    assert call_kwargs["include_tools"] == ["get_balance"]
    assert call_kwargs["include_tools"] is not None
    assert "create_expense" not in call_kwargs["include_tools"]


def test_catalogue_outage_with_empty_allowlist_still_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch_tool_schemas() returning {} exercises the resolver's fallback path."""
    mcp_cls = _install_catalogue(monkeypatch, {})

    with pytest.raises(RuntimeError, match="no MCP tool matched"):
        asyncio.run(factory._build_mcp_tools(_route(), MagicMock()))

    mcp_cls.assert_not_called()


def test_catalogue_outage_with_nonempty_allowlist_keeps_requested_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """During an outage the resolver passes the requested allowlist through unchanged."""
    mcp_cls = _install_catalogue(monkeypatch, {})

    asyncio.run(
        factory._build_mcp_tools(
            _route("get_balance", "list_members"),
            MagicMock(),
        )
    )

    mcp_cls.assert_called_once()
    call_kwargs = mcp_cls.call_args.kwargs
    assert call_kwargs["include_tools"] == ["get_balance", "list_members"]
    assert call_kwargs["include_tools"] is not None
