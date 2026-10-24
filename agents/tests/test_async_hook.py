"""Verify async tool hook properly awaits async next_func."""
import pytest
from unittest.mock import Mock

from courtpay_agents.agent.execution.interceptor import intercept_tool_result


async def async_tool_func(**kwargs):
    return {"success": True, "data": "from_async_tool"}


@pytest.mark.asyncio
async def test_intercept_awaits_async_function():
    result = await intercept_tool_result("test_tool", async_tool_func, {"name": "foo"})
    assert result == {"success": True, "data": "from_async_tool"}


@pytest.mark.asyncio
async def test_intercept_handles_sync_function():
    sync_tool = Mock(return_value={"success": True, "data": "from_sync_tool"})
    result = await intercept_tool_result("test_tool", sync_tool, {"name": "foo"})
    assert result == {"success": True, "data": "from_sync_tool"}
