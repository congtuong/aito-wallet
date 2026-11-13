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
}


@dataclass(frozen=True)
class ActionSpec:
    """One button a decision notification carries."""

    id: str
    label: str
    variant: str = "default"


ACTION_SPECS: dict[str, tuple[ActionSpec, ...]] = {
    "cash_out_approval": (
        ActionSpec("approve", "Xác nhận", "primary"),
        ActionSpec("reject", "Từ chối", "destructive"),
    ),
    "transfer_approval": (
        ActionSpec("approve", "Đã nhận tiền", "primary"),
        ActionSpec("reject", "Chưa nhận được", "destructive"),
    ),
    "settlement_created": (ActionSpec("confirm", "Xác nhận đã nhận tiền", "primary"),),
}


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
    "transfer_approval": ("/t/{tenant}/finance?tab=settle", "/t/{tenant}/share/settle"),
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
    cash-out id.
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
    return {"app": app, "share": portal_path.format(tenant=tenant_id)}
