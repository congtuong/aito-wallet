import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator

from courtpay.schemas.phone import PhoneStr


class MemberCreate(BaseModel):
    """Admin-initiated member creation.

    ``user_id`` links the row to an existing account. When it is omitted
    the member is a *ghost*: it authenticates with a PIN, and the
    plaintext PIN is returned once in the response so the admin can hand
    it over out of band.
    """

    name: str
    # Required. The phone is the member's identifier: it is what they
    # type at the group's shared portal link, and it is what links a
    # ghost row to the account they create on first sign-in.
    phone: PhoneStr
    role: str = "member"
    user_id: uuid.UUID | None = None


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: PhoneStr = None
    role: str | None = None


class MemberResolveResponse(BaseModel):
    """One member resolved from an exact name (or an explicit id)."""

    id: uuid.UUID
    name: str
    role: str


class MemberResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    # Ghost rows have ``user_id IS NULL``; the row exists pre-account and
    # only links to a User once a real user registers with a matching phone.
    user_id: uuid.UUID | None = None
    name: str
    phone: str | None = None
    balance: int
    remaining_debt: int = 0
    credit: int = 0
    role: str
    joined_at: datetime
    archived_at: datetime | None = None
    # PIN auth state — populated only for rows that have a PIN set
    # (ghosts + real-user rows opted into alternate auth). Never
    # exposed in plaintext; this is just a marker so the UI can
    # surface a "PIN login" hint next to the member.
    pin_hash: str | None = None

    model_config = {"from_attributes": True}


class MemberCreateResponse(MemberResponse):
    """A newly created member.

    ``pin`` carries the plaintext PIN once, for a member created
    without an account. It is the only time the plaintext exists — the
    database only ever stores the bcrypt hash.
    """

    pin: str | None = None


class SetPinRequest(BaseModel):
    """Body for setting a member's sign-in PIN.

    ``pin`` is the six-digit PIN the member will type at the group's
    shared link. ``current_pin`` is required when the member already has
    a PIN: changing a credential requires knowing the old one.
    """

    pin: str
    current_pin: str | None = None
    # The code emailed to the member's account, confirming the change.
    # Required for a member with an account; a ghost has no email to
    # confirm with and keeps the current-PIN rule.
    email_code: str | None = None

    @field_validator("pin")
    @classmethod
    def _six_digits(cls, value: str) -> str:
        """The PIN is six digits — the same rule the tenant invite PIN uses."""
        if not value.isdigit() or len(value) != 6:
            raise ValueError("PIN must be exactly 6 digits")
        return value


class ResetPinResponse(BaseModel):
    """Response body for admin-initiated PIN reset.

    The plaintext PIN is returned **once** so the admin can share it
    out-of-band. The backend never stores or returns the plaintext
    again — only the bcrypt hash.
    """

    member_id: uuid.UUID
    pin: str
