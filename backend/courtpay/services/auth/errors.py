"""Errors raised by the auth service layer. Kept separate from ``service.py``
to avoid circular imports between ``auth`` and ``tenants`` services — both
raise ``PinRequiredError`` when a tenant requires an invite PIN."""


class PinRequiredError(Exception):
    """Raised when a join attempt targets a PIN-protected tenant without
    supplying the PIN. Routers map this to HTTP 400 with discriminator
    ``pin_required`` so the frontend can branch without parsing free text."""

    def __init__(self, tenant_id: str | None = None) -> None:
        self.tenant_id = tenant_id
        super().__init__("PIN is required for this group")


class EmailNotVerifiedError(Exception):
    """Raised by ``requires_verified_email`` when the caller hasn't
    completed the 6-digit code flow. Routers map this to HTTP 403 with
    discriminator ``email_not_verified`` so the frontend can show the
    banner / re-open the wizard."""


class PasswordNotSetError(Exception):
    """Raised by ``login`` when the account exists, its address is confirmed,
    and it carries no password — an account created by an OAuth sign-in.

    HTTP 403 with discriminator ``password_not_set``: telling this person to
    "verify your email" is both wrong (it already is) and a dead end (there
    is no code to claim). Routers map it so the frontend can point at the
    provider button or the forgot-password flow instead."""


class CodeInvalidError(Exception):
    """Raised by ``VerificationService.verify_code`` when the supplied
    code doesn't match the stored hash. HTTP 401 with discriminator
    ``code_invalid``."""


class CodeExpiredError(Exception):
    """Raised when the stored code's TTL has elapsed. HTTP 401 with
    discriminator ``code_expired``."""


class CodeRateLimitedError(Exception):
    """Raised when the per-email send/resend bucket is exhausted. HTTP
    429 with discriminator ``rate_limited``."""


class EmailAlreadyRegisteredError(Exception):
    """Raised by verify-code when the email already belongs to a
    verified user. HTTP 401 with discriminator ``email_taken``. The
    check runs on the user row before the submitted code is compared, so
    the discriminator does disclose that the address is a verified
    account; the frontend uses it to route that user to the app."""
