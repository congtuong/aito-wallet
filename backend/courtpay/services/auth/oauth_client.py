"""Google OAuth client — authorize URL + code exchange.

Thin wrapper around ``httpx.AsyncClient`` so tests can swap the transport
via ``monkeypatch`` on the instance methods instead of patching module-level
``httpx``. ``settings.GOOGLE_CLIENT_ID`` / ``GOOGLE_CLIENT_SECRET`` /
``GOOGLE_REDIRECT_URI`` come from environment; missing CLIENT_ID raises
``OAuthNotConfiguredError`` at call-time so the router can map to 503.
"""

from __future__ import annotations

import base64
import json
from urllib.parse import urlencode

import httpx

from courtpay.config import settings

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_SCOPES = ("openid", "email", "profile")


class OAuthNotConfiguredError(Exception):
    """Raised when ``GOOGLE_CLIENT_ID`` is missing. Router maps to 503."""


class GoogleOAuthClient:
    """Single-purpose client. Stateless — created per request, injected
    with the app's settings so tests can override via the constructor."""

    def __init__(
        self,
        *,
        client_id: str | None = None,
        client_secret: str | None = None,
        redirect_uri: str | None = None,
    ) -> None:
        self._client_id = (
            client_id if client_id is not None else settings.GOOGLE_CLIENT_ID
        )
        self._client_secret = (
            client_secret
            if client_secret is not None
            else settings.GOOGLE_CLIENT_SECRET
        )
        self._redirect_uri = (
            redirect_uri if redirect_uri is not None else settings.GOOGLE_REDIRECT_URI
        )

    @property
    def is_configured(self) -> bool:
        return bool(self._client_id and self._client_secret)

    def authorize_url(self, *, state: str) -> str:
        """Build the consent-screen URL. Raises if config is missing."""
        if not self.is_configured:
            raise OAuthNotConfiguredError("GOOGLE_CLIENT_ID is not set")
        params = {
            "response_type": "code",
            "client_id": self._client_id,  # type: ignore[arg-type]
            "redirect_uri": self._redirect_uri,
            # Scopes are space-separated. Joining them with "+" and then
            # urlencoding produced a literal ``openid+email+profile``, which
            # Google rejects as one unknown scope (400 invalid_scope).
            "scope": " ".join(GOOGLE_SCOPES),
            "state": state,
            "access_type": "online",
            "prompt": "select_account",
        }
        return f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"

    async def exchange_code(self, *, code: str) -> dict:
        """POST ``code`` to Google's token endpoint. Return parsed claims.

        On any httpx failure or non-200 response, raise ``OAuthExchangeError``
        so the router can map to 400 ``oauth_exchange_failed``.

        We do NOT verify the id_token signature against Google's JWKS —
        the token is fetched over TLS directly from Google, and the only
        downstream trust we place on it is the ``sub`` (stable user id).
        Verifying JWKS here would force us to ship a public-key cache and
        re-verify on every login; the protocol's threat model assumes the
        token channel itself is authenticated by TLS + Google's client_id/SEC
        exchange.
        """
        if not self.is_configured:
            raise OAuthNotConfiguredError("GOOGLE_CLIENT_ID is not set")
        form = _build_token_form(
            code=code,
            client_id=self._client_id,  # type: ignore[arg-type]
            client_secret=self._client_secret,  # type: ignore[arg-type]
            redirect_uri=self._redirect_uri,
        )
        response = await _post_token_request(form)
        _ensure_token_response_ok(response)
        payload = _parse_token_payload(response)
        id_token = _extract_id_token(payload)
        claims = _decode_jwt_claims(id_token)
        _ensure_required_claims(claims)
        return claims


def _build_token_form(
    *,
    code: str,
    client_id: str | None,
    client_secret: str | None,
    redirect_uri: str | None,
) -> dict:
    """Build the form body posted to Google's token endpoint."""
    return {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }


async def _post_token_request(form: dict) -> httpx.Response:
    """POST the token form to Google, mapping transport failures."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as http:
            response = await http.post(
                GOOGLE_TOKEN_URL,
                data=form,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.HTTPError as exc:
        raise OAuthExchangeError(f"token endpoint unreachable: {exc}") from exc
    return response


def _ensure_token_response_ok(response: httpx.Response) -> None:
    """Raise when Google answered with a non-200 status."""
    if response.status_code != 200:
        raise OAuthExchangeError(
            f"token endpoint returned {response.status_code}: {response.text}"
        )


def _parse_token_payload(response: httpx.Response) -> dict:
    """Parse the token response body as JSON."""
    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        raise OAuthExchangeError("token endpoint returned non-JSON body") from exc
    return payload


def _extract_id_token(payload: dict) -> str:
    """Pull the ``id_token`` string out of the token payload."""
    id_token = payload.get("id_token")
    if not isinstance(id_token, str) or not id_token:
        raise OAuthExchangeError("id_token missing from token response")
    return id_token


def _ensure_required_claims(claims: dict) -> None:
    """Require the ``sub``/``email`` claims used downstream."""
    if "sub" not in claims or "email" not in claims:
        raise OAuthExchangeError("id_token missing required claims (sub/email)")


class OAuthExchangeError(Exception):
    """Raised when the Google token endpoint fails. Router → 400."""


def _decode_jwt_claims(id_token: str) -> dict:
    """Parse the payload section of a JWT without verifying the signature.

    The token came over TLS from Google, which is the trust anchor here.
    See ``GoogleOAuthClient.exchange_code`` for the rationale on skipping
    JWKS verification at this layer.
    """
    parts = id_token.split(".")
    if len(parts) < 2:
        raise OAuthExchangeError("malformed id_token (wrong segment count)")
    payload_segment = parts[1]
    # base64url → base64 → pad to multiple of 4.
    padded = payload_segment + "=" * (-len(payload_segment) % 4)
    try:
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise OAuthExchangeError("id_token payload not base64url") from exc
    try:
        return json.loads(decoded)
    except json.JSONDecodeError as exc:
        raise OAuthExchangeError("id_token payload not JSON") from exc
