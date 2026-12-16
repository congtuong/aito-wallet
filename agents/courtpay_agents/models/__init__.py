"""Database models for agents service.

The model *classes* live in their own modules and are imported from
there. This package deliberately does not re-export them: a package that
imports its own submodules, while those submodules import back into the
same package, is an import cycle — and the hub it forms is a trap for
every module that then imports a model "from the package".

The model *modules* are imported below so the ORM registers their
tables no matter which one a caller happens to import first. Import
the class from the module that defines it.
"""

from courtpay_agents.models import agent_session  # noqa: F401
from courtpay_agents.models import bank_config  # noqa: F401
from courtpay_agents.models import event  # noqa: F401
from courtpay_agents.models import evolution  # noqa: F401
from courtpay_agents.models import settlement  # noqa: F401
from courtpay_agents.models import telegram_link  # noqa: F401
from courtpay_agents.models import telegram_link_token  # noqa: F401
from courtpay_agents.models import tenant  # noqa: F401
from courtpay_agents.models import tenant_member  # noqa: F401
from courtpay_agents.models import tenant_telegram_group  # noqa: F401
from courtpay_agents.models import tool_call_example  # noqa: F401
from courtpay_agents.models import transfer  # noqa: F401
from courtpay_agents.models import user  # noqa: F401
from courtpay_agents.models import user_api_key  # noqa: F401
from courtpay_agents.models import user_skill_profile  # noqa: F401
from courtpay_agents.models.base import Base, BaseMixin

__all__ = ["Base", "BaseMixin"]
