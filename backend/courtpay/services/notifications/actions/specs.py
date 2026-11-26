"""Where each notification points, and which of them are actionable.

One table for two jobs:

* ``links_for`` gives the destination per audience — staff use the management
  app, everyone else the member portal. Before this table every producer
  hand-built a URL and most fell back to ``/debts``, a route that does not
  exist.
* ``ACTION_SPECS`` names the decisions (approve/reject/confirm) a type carries;
  the token layer mints one token per action, the dispatchers render them and
  the executor routes them back to the owning service.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

#: Where a decision applies: the token is bound to this target.
TARGET_KEYS: dict[str, tuple[str, str]] = {
    "cash_out_approval": ("cash_out", "cash_out_id"),
    "transfer_approval": ("transfer", "payment_id"),
    "settlement_created": ("settlement", "batch_id"),
    "event_created": ("event", "event_id"),
    "event_reminder": ("event", "event_id"),
}

#: Notification kinds whose decision is an RSVP on an event.
EVENT_TYPES = frozenset({"event_created", "event_reminder"})


@dataclass(frozen=True)
class ActionSpec:
    """One button a decision notification carries."""

    id: str
    label: str
    variant: str = "default"
    description: str = ""


ACTION_SPECS: dict[str, tuple[ActionSpec, ...]] = {
    "cash_out_approval": (
        ActionSpec(
            "approve",
            "Xác nhận",
            "primary",
            "Chỉ xác nhận hóa đơn là có thật và phần chi phí của bạn đúng. "
            "Không chuyển tiền ở bước này; khi đủ phiếu, hóa đơn chốt và bạn "
            "nhận thông báo thanh toán.",
        ),
        ActionSpec(
            "reject",
            "Từ chối",
            "destructive",
            "Báo hóa đơn sai hoặc phần của bạn không đúng. Đủ số người từ chối, "
            "hóa đơn sẽ bị hủy.",
        ),
    ),
    "transfer_approval": (
        ActionSpec(
            "approve",
            "Đã nhận tiền",
            "primary",
            "Xác nhận bạn đã nhận được khoản tiền này. Khoản nợ được ghi nhận "
            "đã trả và số dư hai bên được cập nhật.",
        ),
        ActionSpec(
            "reject",
            "Chưa nhận được",
            "destructive",
            "Báo bạn chưa nhận được tiền. Khoản nợ vẫn còn hiệu lực và tiếp tục "
            "hiện trong danh sách cần thanh toán.",
        ),
    ),
    "settlement_created": (
        ActionSpec(
            "confirm",
            "Xác nhận đã nhận tiền",
            "primary",
            "Xác nhận bạn đã nhận tiền tất toán. Hệ thống ghi nhận các khoản nợ "
            "trong lần tất toán này đã được trả.",
        ),
    ),
    "event_created": (
        ActionSpec(
            "join",
            "Tham gia",
            "primary",
            "Xác nhận bạn sẽ có mặt. Không tạo khoản chi và không cần chuyển "
            "tiền; chi phí (nếu có) chỉ được tạo sau khi chốt danh sách.",
        ),
        ActionSpec(
            "decline",
            "Từ chối",
            "outline",
            "Báo bạn không tham gia được. Danh sách được cập nhật ngay và bạn "
            "có thể đổi lại trong ứng dụng khi bình chọn còn mở.",
        ),
    ),
    "event_reminder": (
        ActionSpec(
            "join",
            "Tham gia",
            "primary",
            "Xác nhận bạn sẽ có mặt. Không tạo khoản chi và không cần chuyển "
            "tiền; chi phí (nếu có) chỉ được tạo sau khi chốt danh sách.",
        ),
        ActionSpec(
            "decline",
            "Từ chối",
            "outline",
            "Báo bạn không tham gia được. Danh sách được cập nhật ngay và bạn "
            "có thể đổi lại trong ứng dụng khi bình chọn còn mở.",
        ),
    ),
}


#: A top-up request has no debt side: approving credits the payer, rejecting
#: voids the request. It shares the ``transfer_approval`` notification type,
#: but only staff get actionable links (``can_decide=True``); the payer gets a
#: separate informational notification with no buttons.
_TOPUP_TRANSFER_DESCRIPTIONS = {
    "approve": (
        "Xác nhận nhóm đã nhận khoản nộp này. Khoản nộp được ghi có cho người "
        "nộp và số dư được cập nhật."
    ),
    "reject": (
        "Báo chưa nhận được khoản nộp này. Yêu cầu nộp tiền bị từ chối và không "
        "được ghi có."
    ),
}


def is_topup(metadata: dict | None) -> bool:
    """Whether this notification is about a top-up rather than a debt."""
    return (metadata or {}).get("transfer_kind") == "topup"


def is_topup_review(notification_type: str, metadata: dict | None) -> bool:
    """Whether this decision belongs to a top-up (no debt, admin-only confirm)."""
    return notification_type == "transfer_approval" and is_topup(metadata)


def description_for(
    notification_type: str, action_id: str, metadata: dict | None = None
) -> str:
    """What pressing this button does, for previews and message copy."""
    if is_topup_review(notification_type, metadata):
        return _TOPUP_TRANSFER_DESCRIPTIONS.get(action_id, "")
    for spec in ACTION_SPECS.get(notification_type, ()):
        if spec.id == action_id:
            return spec.description
    return ""


#: Notification types that carry a deep link, and the path shape they use.
_LINKS: dict[str, tuple[str, str]] = {
    # app path, portal path — ``{cash_out}`` is replaced when present.
    "cash_out_created": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "cash_out_closed": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "cash_out_approval": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "event_created": (
        "/t/{tenant}/events",
        "/t/{tenant}/share/events",
    ),
    "event_reminder": (
        "/t/{tenant}/events",
        "/t/{tenant}/share/events",
    ),
    "event_converted": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "debt_transfer_created": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_created": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_confirmed": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_received": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_payment_requested": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "transfer_approval": ("/t/{tenant}/finance?tab=settle", "/t/{tenant}/share/settle"),
    "transfer_topup_submitted": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
}


def target_for(
    notification_type: str, metadata: dict | None
) -> tuple[str, uuid.UUID] | None:
    """The (target_type, target_id) a decision notification is about."""
    spec = TARGET_KEYS.get(notification_type)
    if spec is None:
        return None
    target_type, key = spec
    raw = (metadata or {}).get(key)
    if raw is None:
        return None
    try:
        return target_type, uuid.UUID(str(raw))
    except (TypeError, ValueError):
        return None


def links_for(
    notification_type: str,
    tenant_id: uuid.UUID,
    metadata: dict | None,
) -> dict[str, str] | None:
    """The app and portal destinations, or None when the type has no page.

    A producer that already computed an exact path (``metadata.deep_link``)
    wins for the app audience — that is how the event-convert link carries the
    cash-out id — and ``metadata.deep_link_share`` does the same for the
    portal audience (the event-created link carries the event id).
    """
    shape = _LINKS.get(notification_type)
    if shape is None:
        return None

    app_path, portal_path = shape
    cash_out = (metadata or {}).get("cash_out_id")
    cash_out_segment = str(cash_out) if cash_out else ""
    app = (metadata or {}).get("deep_link")
    if not isinstance(app, str) or not app.strip():
        app = app_path.format(tenant=tenant_id, cash_out=cash_out_segment)
        if app.endswith("cashOut="):
            app = app[: -len("?cashOut=")]
    share = (metadata or {}).get("deep_link_share")
    if not isinstance(share, str) or not share.strip():
        share = portal_path.format(tenant=tenant_id)
    return {"app": app, "share": share}
