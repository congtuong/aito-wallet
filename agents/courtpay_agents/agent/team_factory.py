# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Team variant of the agent factory: one member agent per module.

Side-by-side comparison target for ``factory.create_agent``. Same tenant
isolation, same MCP tool lists, same hooks — the difference is *who*
decides which module's tools run:

- ``factory``: ``routing.route_for_session`` decides in code.
- ``team_factory``: an Agno ``Team`` in ``route`` mode decides, with each
  module's skill as a member agent.

Not wired into any router yet. The benchmark script
(``scripts/bench_agents.py``) builds both and compares them on the same
turns.
"""

from __future__ import annotations

import datetime
import logging
import uuid
from typing import Any

from agno.agent import Agent
from agno.guardrails import PromptInjectionGuardrail
from agno.team import Team
from agno.team.mode import TeamMode
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.execution.interceptor import (
    intercept_tool_result,
    reset_tool_call_ledger,
)
from courtpay_agents.agent.llm.container import build_llm_config_service
from courtpay_agents.agent.llm.model_factory import LiteLLMModelFactory
from courtpay_agents.agent.prompts import build_system_prompt
from courtpay_agents.agent.routing import (
    READ_ONLY_TOOLS,
    module_rules,
    module_tools,
)
from courtpay_agents.agent.tools.mcp_catalog import resolve_tool_list_async
from courtpay_agents.auth_context import auth_token_var
from courtpay_agents.config import settings

logger = logging.getLogger(__name__)

# One line per member: the leader reads these to pick a specialist, so they
# name the user-visible job, not the internal module.
MEMBER_ROLES: dict[str, str] = {
    "module-member": "Thành viên nhóm: danh sách, thêm/sửa/xoá, số dư từng người.",
    "module-expense": "Khoản chi và hoá đơn: ghi chi phí, đọc hoá đơn, chi tiết khoản chi.",
    "module-debt": "Công nợ: ai nợ ai, chuyển khoản, tất toán, QR chuyển tiền.",
    "module-event": "Sự kiện: tạo, bình chọn, đóng bình chọn, chuyển thành khoản chi.",
    "module-recurring": "Khoản định kỳ: tạo, bật/tắt, chạy, sửa, xoá.",
    "module-reporting": "Báo cáo: tổng chi, báo cáo tháng, tổng quan quỹ.",
}

LEADER_INSTRUCTIONS = """Bạn điều phối một nhóm chuyên gia CourtPay.

- Chọn đúng một chuyên gia theo mô tả vai trò của họ, rồi giao lại nguyên văn yêu cầu của user.
- Không viết lại yêu cầu, không thêm thông tin, không tự trả lời thay chuyên gia.
- Nếu không chuyên gia nào khớp, dùng tool đọc của bạn để tra cứu và trả lời trực tiếp.
- Không bịa dữ liệu; câu trả lời cuối cùng là của chuyên gia, giữ nguyên nội dung."""


def member_tools_for(
    module: str, allowed: frozenset[str] | None = None
) -> tuple[str, ...]:
    """A module's tools, optionally narrowed to ``allowed``.

    Pure: no MCP connection. ``allowed`` can only remove names, never add,
    so a benchmark allowlist cannot leak a write tool into a member.
    """
    tools = module_tools().get(module, ())
    if allowed is None:
        return tools
    return tuple(t for t in tools if t in allowed)


def _mcp_params(tenant_id: str, member_id: str) -> StreamableHTTPClientParams:
    """Same verified tenant/member headers as ``factory._build_mcp_server_params``."""
    return StreamableHTTPClientParams(
        url=settings.MCP_URL,
        headers={
            "Host": "localhost:8002",
            "X-MCP-API-Key": settings.MCP_API_KEY,
            "X-Tenant-Id": tenant_id,
            "X-Member-Id": member_id,
            **(
                {"Authorization": f"Bearer {token}"}
                if (token := auth_token_var.get())
                else {}
            ),
        },
        timeout=datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS),
    )


async def _tools_for(
    names: tuple[str, ...], params: StreamableHTTPClientParams
) -> MCPTools:
    """An MCP connection exposing only ``names`` that the server really has.

    Fails closed: Agno reads ``include_tools=None`` as *every* tool, so an
    empty intersection must raise instead of quietly exposing the full
    catalogue (writes included).
    """
    include, _missing = await resolve_tool_list_async(names)
    if not include:
        raise RuntimeError(f"no MCP tool matched {names!r}")
    return MCPTools(
        transport="streamable-http",
        server_params=params,
        include_tools=include,
    )


async def create_team(
    session_id: str,
    tenant_id: str,
    member_id: str,
    db: AsyncSession,
    user_id: str | None = None,
    member_name: str | None = None,
    post_hooks: list[Any] | None = None,
    allow_tools: tuple[str, ...] | None = None,
) -> Team:
    """A ``route``-mode team with one member agent per module.

    Members carry their module's tools and rules; the leader carries the
    read-only tools so an unmatched question is still answerable.

    ``allow_tools`` narrows every member (and the leader) to that set. A
    benchmark passes the read-only allowlist so no prompt can reach a
    write tool; production leaves it None and relies on the route.
    """
    if not user_id:
        from courtpay_agents.agent.llm.domain import MissingLLMKeyError

        raise MissingLLMKeyError()
    llm_config = await build_llm_config_service(db).resolve(uuid.UUID(user_id))
    factory = LiteLLMModelFactory()

    params = _mcp_params(tenant_id, member_id)
    rules_by_module = module_rules()

    members: list[Agent] = []
    allowed = set(allow_tools) if allow_tools is not None else None
    for module, role in MEMBER_ROLES.items():
        tools = member_tools_for(
            module, frozenset(allowed) if allowed is not None else None
        )
        if not tools:
            continue
        members.append(
            Agent(
                id=module,
                name=module,
                role=role,
                model=factory.build(llm_config),
                tools=[await _tools_for(tools, params)],
                pre_hooks=[PromptInjectionGuardrail(), reset_tool_call_ledger],
                tool_hooks=[intercept_tool_result],
                # Reflection is a model call per agent; the team's post hook
                # already runs once per turn. Members stay silent.
                post_hooks=[],
                instructions=[
                    build_system_prompt(
                        rules_by_module.get(module, ""), tools, member_name
                    )
                ],
                db=None,
                store_media=False,
                add_history_to_context=False,
            )
        )

    leader_names = READ_ONLY_TOOLS
    if allowed is not None:
        leader_names = tuple(t for t in leader_names if t in allowed)
    leader_tools = await _tools_for(leader_names, params)
    return Team(
        name="courtpay-team",
        model=factory.build(llm_config),
        members=members,
        tools=[leader_tools],
        mode=TeamMode.route,
        # Pass the user's text through untouched: the leader picks a member,
        # it does not rewrite the request.
        determine_input_for_members=False,
        instructions=[LEADER_INSTRUCTIONS],
        pre_hooks=[PromptInjectionGuardrail(), reset_tool_call_ledger],
        tool_hooks=[intercept_tool_result],
        post_hooks=post_hooks if post_hooks is not None else [],
        session_id=session_id,
        user_id=user_id,
        db=None,
        add_history_to_context=False,
        store_media=False,
        add_datetime_to_context=True,
        debug_mode=False,
    )
