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