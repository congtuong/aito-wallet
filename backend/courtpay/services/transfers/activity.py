"""The activity log the transfer service writes.

Leaf module: the transfer service and its mixins import this, never each
other.

``log_activity`` is resolved on the ``transfers.service`` module at CALL
time, because the test suite patches it there::

    patch("courtpay.services.transfers.service.log_activity", ...)
"""

from __future__ import annotations

import sys
from typing import Any


def log_activity(*args: Any, **kwargs: Any) -> Any:
    """Record an activity row.

    Resolved through ``transfers.service`` so that a patch of that name
    takes effect.
    """
    module = sys.modules.get("courtpay.services.transfers.service")
    if module is None:
        from courtpay.shared.activity import log_activity as _log_activity

        return _log_activity(*args, **kwargs)
    return module.log_activity(*args, **kwargs)
