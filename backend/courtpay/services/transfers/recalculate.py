"""The balance recalculation the transfer service triggers.

Leaf module: the transfer service and its mixins import this, never each
other.

``recalculate`` is resolved on the ``transfers.service`` module at CALL
time, because the test suite patches it there::

    patch("courtpay.services.transfers.service.recalculate", ...)
"""

from __future__ import annotations

import sys
from typing import Any


def recalculate(*args: Any, **kwargs: Any) -> Any:
    """Recalculate a member's balance.

    Resolved through ``transfers.service`` so that a patch of that name
    takes effect.
    """
    module = sys.modules.get("courtpay.services.transfers.service")
    if module is None:
        from courtpay.services.members.balance import recalculate as _recalculate

        return _recalculate(*args, **kwargs)
    return module.recalculate(*args, **kwargs)
