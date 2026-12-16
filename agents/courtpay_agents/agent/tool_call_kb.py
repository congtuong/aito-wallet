"""A tool-call knowledge base, separate from the cortexmem memory.

One table, one job: remember how each tool was *successfully* called, so the
next turn can be shown a handful of real call shapes. It shares nothing with
the user profile, the Qdrant engrams or the learned lessons, and needs no
embedding key — matching is by tool name plus intent tokens.

What is stored is a masked example: parameter keys as-is, enum-like literal
values kept (``status="pending"``, ``split_type="equal"``), everything else
replaced by a placeholder (money → 0, names/free text → "<text>"). The model
learns the call shape, never another member's name or amount.

The intent is not stored as text either: it is reduced to allowlisted
feature words (``balance``, ``debt``, ``qr`` ...). Anything else — names,
amounts, free sentences — is dropped before the row is written.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

_log = logging.getLogger("courtpay_agents.agent.tool_call_kb")

# Keys whose values are part of the tool's contract, not user data.
ENUM_KEYS = frozenset(
    {
        "status",
        "split_type",
        "scope",
        "type",
        "kind",
        "currency",
        "direction",
        "mode",
        "role",
    }
)
_ENUM_VALUE = re.compile(r"[a-z_]{1,24}")
# Allowlisted intent features. A feature is stored only when one of its
# trigger phrases appears in the user's message; the message itself never is.
INTENT_FEATURES: dict[str, tuple[str, ...]] = {
    "balance": ("số dư", "so du", "balance"),
    "debt": ("nợ", "no", "công nợ", "cong no", "debt", "owe"),
    "expense": ("chi phí", "chi phi", "khoản chi", "khoan chi", "hóa đơn", "hoá đơn", "hoa don", "expense", "bill"),
    "transfer": ("chuyển khoản", "chuyen khoan", "transfer"),
    "settle": ("tất toán", "tat toan", "settle", "thanh toán", "thanh toan", "trả nợ", "tra no"),
    "qr": ("qr", "vietqr", "mã chuyển"),
    "member": ("thành viên", "thanh vien", "member"),
    "event": ("sự kiện", "su kien", "event", "lịch đánh", "lich danh"),
    "recurring": ("định kỳ", "dinh ky", "recurring"),
    "report": ("báo cáo", "bao cao", "report", "tổng kết", "tong ket", "monthly", "tháng này", "thang nay"),
    "expense_history": ("lịch sử", "lich su", "history", "gần nhất", "gan nhat"),
    "confirm": ("xác nhận", "xac nhan", "confirm", "duyệt", "duyet", "approve"),
    "cancel": ("huỷ", "hủy", "huy", "cancel"),
    "create": ("tạo", "tao", "create", "thêm", "them", "add"),
    "list": ("danh sách", "danh sach", "list", "liệt kê", "liet ke"),
    "status": ("trạng thái", "trang thai", "status", "pending", "chờ"),
}

MAX_LIMIT = 6
MAX_ROWS_SCANNED = 200
_DELEGATION_PREFIX = "delegate"


def _mask_value(key: str, value: Any) -> Any:
    """A masked stand-in for one argument value."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return 0
    if isinstance(value, str):
        if key in ENUM_KEYS and _ENUM_VALUE.fullmatch(value):
            return value
        return "<text>"
    if isinstance(value, list):
        return [_mask_value(key, v) for v in value[:3]]
    if isinstance(value, dict):
        # Keys inside a dict (e.g. custom_splits member names) are user data.
        return {
            f"<key_{i + 1}>": _mask_value(key, v)
            for i, (_, v) in enumerate(list(value.items())[:3])
        }
    return "<value>"


def mask_args(args: Any) -> dict[str, Any]:
    """Mask a tool's arguments down to their teaching value."""
    if not isinstance(args, dict):
        return {}
    return {str(k): _mask_value(str(k), v) for k, v in args.items()}


def arg_shape(masked: dict[str, Any]) -> str:
    """The dedupe key of a call: its sorted argument names."""
    return ",".join(sorted(masked)) or "()"


_FEATURE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        name,
        re.compile(
            r"(?<![0-9a-zà-ỹ_])"
            + "|".join(re.escape(trigger) for trigger in triggers)
            + r"(?![0-9a-zà-ỹ_])"
        ),
    )
    for name, triggers in INTENT_FEATURES.items()
]


def intent_features(text: str) -> str:
    """Allowlisted feature words of an intent, space-joined — never the text.

    Triggers match on word boundaries, so "chi" in "chị" or "no" inside a
    name does not create a feature.
    """
    lowered = (text or "").lower()
    found = [name for name, pattern in _FEATURE_PATTERNS if pattern.search(lowered)]
    return " ".join(sorted(found))[:200]


def _score(row: Any, query_features: set[str]) -> float:
    """Feature overlap, nudged by how often the call has worked."""
    row_features = set((row.intent_features or "").split())
    overlap = (
        0.0
        if not query_features
        else len(query_features & row_features) / len(query_features)
    )
    return overlap + 0.01 * min(row.success_count, 20)


def _recordable(tool_summary: list[dict[str, Any]] | None) -> list[tuple[str, dict[str, Any]]]:
    """The successful, non-delegation calls worth storing.

    A call with no arguments teaches no parameter lesson and would compete
    with a correct call that does pass them (``get_balance()`` vs
    ``get_balance(name=...)``), so those are skipped.
    """
    out: list[tuple[str, dict[str, Any]]] = []
    for call in tool_summary or []:
        name = str(call.get("name") or "")
        if not name or name.startswith(_DELEGATION_PREFIX):
            continue
        if not call.get("success"):
            continue
        args = mask_args(call.get("args"))
        if arg_shape(args) == "()":
            continue
        out.append((name, args))
    return out


async def record_tool_calls(
    tool_summary: list[dict[str, Any]] | None,
    intent: str,
    session_maker: async_sessionmaker[AsyncSession],
    *,
    tenant_id: str = "",
) -> None:
    """Upsert the successful calls of one run (best-effort, never raises).

    Rows are scoped to the tenant: examples never cross tenant boundaries.
    """
    from courtpay_agents.models.tool_call_example import ToolCallExample

    calls = _recordable(tool_summary)
    if not calls:
        return
    features = intent_features(intent)
    now = datetime.now(timezone.utc)
    scope = str(tenant_id or "")
    try:
        async with session_maker() as session:
            for name, args in calls:
                shape = arg_shape(args)
                existing = (
                    await session.execute(
                        select(ToolCallExample).where(
                            ToolCallExample.tenant_id == scope,
                            ToolCallExample.tool_name == name,
                            ToolCallExample.arg_shape == shape,
                        )
                    )
                ).scalar_one_or_none()
                if existing is not None:
                    existing.success_count += 1
                    existing.args_example = args
                    existing.last_seen_at = now
                    if features and not existing.intent_features:
                        existing.intent_features = features
                else:
                    session.add(
                        ToolCallExample(
                            tenant_id=scope,
                            tool_name=name,
                            arg_shape=shape,
                            args_example=args,
                            intent_features=features,
                            success_count=1,
                            last_seen_at=now,
                        )
                    )
            await session.commit()
    except Exception as exc:  # never break a run over a stored example
        _log.warning("tool-call KB write failed: %s", exc)


async def select_tool_examples(
    tool_names: list[str],
    intent: str,
    session_maker: async_sessionmaker[AsyncSession],
    limit: int = MAX_LIMIT,
    *,
    tenant_id: str = "",
) -> list[Any]:
    """The best examples among the tools exposed this turn (tenant-scoped)."""
    from courtpay_agents.models.tool_call_example import ToolCallExample

    if not tool_names:
        return []
    query_features = set(intent_features(intent).split())
    scope = str(tenant_id or "")
    try:
        async with session_maker() as session:
            rows = (
                await session.execute(
                    select(ToolCallExample)
                    .where(
                        ToolCallExample.tenant_id == scope,
                        ToolCallExample.tool_name.in_(tool_names),
                        ToolCallExample.arg_shape != "()",
                    )
                    .order_by(ToolCallExample.success_count.desc())
                    .limit(MAX_ROWS_SCANNED)
                )
            ).scalars().all()
    except Exception as exc:
        _log.warning("tool-call KB read failed: %s", exc)
        return []
    ranked = sorted(rows, key=lambda r: _score(r, query_features), reverse=True)
    return ranked[:limit]


def render_tool_examples(rows: list[Any]) -> str:
    """The prompt block: call shapes the model may follow."""
    if not rows:
        return ""
    lines = [
        "## Tool call examples (calls that worked before)",
        "Đây là cách gọi đúng đã dùng trước đây. Giá trị là placeholder: giữ đúng tên tham số và kiểu, thay bằng dữ liệu thật của lượt này.",
    ]
    for row in rows:
        args = json.dumps(row.args_example, ensure_ascii=False, separators=(",", ":"))
        lines.append(f"- {row.tool_name}({args})")
    return "\n".join(lines)
