"""HTTP error builders shared by the authentication dependency layer.

``unauthorized`` is the 401 raised when a presented credential is
rejected (bad token, stale session, wrong service key). ``not_authenticated``
is the 401 raised when no credential was presented at all — it carries the
``WWW-Authenticate`` header so a client knows to prompt for a token.

Both live here so the JWT path (``shared/dependencies.py``), the service-auth
path (``shared/service_auth.py``) and the router-level dependencies
(``dependencies.py``) answer with exactly the same response.
"""

from fastapi import HTTPException, status


def unauthorized(detail: str) -> HTTPException:
    """Build the 401 raised when the caller's credentials are rejected."""
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def not_authenticated() -> HTTPException:
    """Build the 401 raised when no credential was presented at all."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
