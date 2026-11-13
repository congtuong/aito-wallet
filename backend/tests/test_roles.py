"""The role vocabulary is one list, shared with the frontend."""

import pathlib
import re

from courtpay.shared.roles import ALL_ROLES, STAFF_ROLES, is_staff

FRONTEND_ROLES = (
    pathlib.Path(__file__).resolve().parents[2]
    / "frontend"
    / "lib"
    / "helpers"
    / "roles.ts"
)


def _frontend_staff_roles() -> set[str]:
    """The staff set the app shell routes with."""
    source = FRONTEND_ROLES.read_text()
    match = re.search(r"STAFF_ROLES\s*=\s*new Set\(\[(.*?)\]\)", source, re.DOTALL)
    assert match, "STAFF_ROLES not found in frontend/lib/helpers/roles.ts"
    return set(re.findall(r'"([a-z_]+)"', match.group(1)))


def test_staff_roles_match_the_frontend():
    """Backend and frontend must agree on who is staff."""
    assert set(STAFF_ROLES) == _frontend_staff_roles()


def test_all_roles_cover_staff():
    assert STAFF_ROLES <= ALL_ROLES
    assert {"member", "guest"} <= ALL_ROLES


def test_is_staff():
    assert is_staff("owner")
    assert is_staff("admin")
    assert is_staff("tenant_admin")
    assert not is_staff("member")
    assert not is_staff("guest")
    assert not is_staff(None)
