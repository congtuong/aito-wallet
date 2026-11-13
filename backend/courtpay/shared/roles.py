"""The role vocabulary shared by every authorization decision.

Frontend mirror: ``frontend/lib/helpers/roles.ts``. A role added here must be
added there too — ``tests/test_roles.py`` fails when the two lists drift.

``is_staff`` is the only admin test. Before this module existed each service
wrote its own tuple, and several of them forgot ``tenant_admin`` — a
tenant_admin could approve a cash-out but not a payment review.
"""

from __future__ import annotations

#: Roles that may use the management app and act on other members' rows.
STAFF_ROLES: frozenset[str] = frozenset({"owner", "admin", "tenant_admin"})

#: Every role the member API accepts.
ALL_ROLES: frozenset[str] = frozenset({*STAFF_ROLES, "member", "guest"})


def is_staff(role: str | None) -> bool:
    """Whether this role may act as staff (management scope)."""
    return role in STAFF_ROLES
