import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, field_validator, model_validator

from courtpay.schemas.phone import PhoneStr


class MemberCreate(BaseModel):
    """Admin-initiated member creation.

    ``user_id`` links the row to an existing account. When it is omitted
    the member is a *ghost*: it authenticates with a PIN, and the
    plaintext PIN is returned once in the response so the admin can hand
    it over out of band.
    """

    name: str
    # One of phone/email is required. Phone is the primary identifier
    # (E.164); email is the alternate for phone-less ghosts. Both are
    # tried when an account joins and the ghost rows are matched.
    phone: PhoneStr = None
    email: EmailStr | None = None
    role: str = "member"
    user_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _needs_a_contact(self) -> "MemberCreate":
        if not self.phone and not self.email:
            raise ValueError("phone or email is required")
        return self


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: PhoneStr = None
    email: EmailStr | None = None
    role: str | None = None


class MemberMergeRequest(BaseModel):
    """Merge the path member (source) into ``target_member_id``.

    The source is archived with ``archived_reason="merged_into:<target>"``;
    the target keeps its id and receives the source's history.
    """

    target_member_id: uuid.UUID


class MemberMeResponse(BaseModel):
    """The caller's own membership in a tenant.

    Used by the app shell and the member portal to decide which surface the
    member belongs on: staff (owner/admin/tenant_admin) use the management
    app; everyone else uses the share-page member portal.
    """

    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID | None = None
    name: str
    email: str | None = None
    phone: str | None = None
    role: str
    pin_hash: str | None = None

    model_config = {"from_attributes": True}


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
    email: str | None = None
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
