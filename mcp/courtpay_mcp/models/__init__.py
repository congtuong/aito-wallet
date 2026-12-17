"""Models package.

The model *classes* live in their own modules and are imported from
there. Re-exporting them here makes this package the hub every model
import goes through — and a package that imports its own submodules
while those submodules import back into the same package is an import
cycle.

The model *modules* are imported below so the ORM registers their
tables no matter which one a caller happens to import first. Import
the class from the module that defines it.
"""

from courtpay_mcp.models import (  # noqa: F401
    activity_log,
    bank_config,
    cash_out,
    cash_out_note,
    event,
    notification,
    notification_action_token,
    recurring_cash_out,
    settlement,
    telegram_link,
    tenant,
    tenant_member,
    transfer,
    user,
)
from courtpay_mcp.models.base import Base, BaseMixin

__all__ = ["Base", "BaseMixin"]
