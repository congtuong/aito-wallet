import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, field_validator, model_validator

from courtpay.schemas.phone import PhoneStr


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    phone: PhoneStr = None

    # Atomic register+join: when a brand-new user arrives via a share link
    # (``/t/<tid>/join?share_token=…``), the backend creates the User AND
    # the TenantMember in a single transaction. Without them, ``register``
    # behaves exactly like before — direct signup with no tenant attach.
    share_token: str | None = None
    tenant_id: uuid.UUID | None = None
    pin: str | None = None


class SendCodeRequest(BaseModel):
    email: EmailStr
    name: str


class VerifyCodeRequest(BaseModel):
    email: EmailStr
    code: str
    password: str
    # Required confirmation — Pydantic enforces ``password ==
    # confirm_password`` and raises 422 on mismatch. The frontend's
    # ``/register`` wizard collects both; the standalone ``/verify-email``
    # re-verify page passes ``confirm_password=password`` so the
    # match-check is a no-op for legacy-logged-in users.
    confirm_password: str
    name: str
    phone: PhoneStr = None
    share_token: str | None = None
    tenant_id: uuid.UUID | None = None
    pin: str | None = None
    # The access token the member received when they signed in with their
    # PIN at the group's shared link. It is the proof that they are the
    # member the portal identified, so the registration can link their
    # ghost row to the new account — including for a row that has no
    # phone on file, which the phone match cannot find. A token that is
    # not a ghost token is ignored.
    ghost_token: str | None = None

    @model_validator(mode="after")
    def _passwords_match(self) -> "VerifyCodeRequest":
        if self.password != self.confirm_password:
            raise ValueError("passwords do not match")
        return self


class ResendCodeRequest(BaseModel):
    email: EmailStr


class EmailDispatchResponse(BaseModel):
    email_sent: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token: str
    # ``user_id`` is None for ghost rows (``user_id IS NULL`` on
    # TenantMember). The caller is a member without a User record; the
    # JWT carries ``sub=member_id`` in that case.
    user_id: uuid.UUID | None = None
    name: str | None = None
    email: str | None = None

    # Populated only when register ran with share context (atomic
    # register+join). Lets the frontend route straight to
    # ``/t/<tenantId>/dashboard`` without a follow-up ``/me`` call.
    tenant_id: uuid.UUID | None = None
    member_id: uuid.UUID | None = None
    # The member a ghost belongs to: the name to prefill and the phone or
    # email the account must carry, so the ghost row is linked to it.
    member_name: str | None = None
    member_phone: str | None = None
    member_email: str | None = None


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class GhostLoginRequest(BaseModel):
    """PIN-based auth for any active tenant member (ghost or linked).

    ``share_token`` is a contract check — we don't re-verify it here
    because the caller already gated on it (e.g. via the share landing
    page). We accept it as-is so the JWT can carry the same context the
    caller has.

    The member is identified two ways, and the group uses the first:

    - ``phone`` — the number the member gave the group. It is resolved
      inside the tenant the share token names.
    - ``email`` — the alternate identifier for a phone-less ghost. Also
      resolved inside the share token's tenant.
    - ``member_id`` — a legacy per-member link. Still accepted, because
      those links are already in group chats.
    """

    share_token: str
    phone: str | None = None
    email: str | None = None
    member_id: str | None = None
    pin: str

    @model_validator(mode="after")
    def _needs_an_identifier(self) -> "GhostLoginRequest":
        if not self.phone and not self.email and not self.member_id:
            raise ValueError("phone, email, or member_id is required")
        return self


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class MessageResponse(BaseModel):
    message: str


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    phone: str | None = None
    created_at: datetime
    # Email-verification gate. Backwards-compatible: callers that ignore
    # unknown fields stay green; new callers gate write-paths on this bool.
    email_verified: bool = False
    # Ghost (PIN-only) members have no ``users`` row — their session is
    # identified by the member row instead. The app shell needs the member
    # and tenant ids to render the portal session.
    is_ghost: bool = False
    member_id: uuid.UUID | None = None
    tenant_id: uuid.UUID | None = None
    role: str | None = None
    # The payer's own banking app, preselected in the payment dialog.
    preferred_bank_app: str | None = None

    model_config = {"from_attributes": True}


class UserBankAccountUpdate(BaseModel):
    bank_bin: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None
    momo_link: str | None = None
    preferred_bank_app: str | None = None

    @field_validator("momo_link", mode="before")
    @classmethod
    def _momo_link(cls, value: str | None) -> str | None:
        from courtpay.utils.payment_links import normalize_momo_link

        return normalize_momo_link(value)

    @field_validator("preferred_bank_app", mode="before")
    @classmethod
    def _preferred_bank_app(cls, value: str | None) -> str | None:
        from courtpay.utils.payment_links import normalize_bank_app_id

        return normalize_bank_app_id(value)


class UserBankAccountResponse(BaseModel):
    bank_bin: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None
    momo_link: str | None = None
    preferred_bank_app: str | None = None
    is_configured: bool


class PaymentPreferenceUpdate(BaseModel):
    """The payer's app only; never touches the payout fields."""

    preferred_bank_app: str | None = None

    @field_validator("preferred_bank_app", mode="before")
    @classmethod
    def _preferred_bank_app(cls, value: str | None) -> str | None:
        from courtpay.utils.payment_links import normalize_bank_app_id

        return normalize_bank_app_id(value)


class PaymentPreferenceResponse(BaseModel):
    preferred_bank_app: str | None = None


class UserWebhookSecretResponse(BaseModel):
    webhook_secret: str


class NotificationPreferencesUpdate(BaseModel):
    """The optional external channels a user may turn on or off.

    In-app is intentionally absent: it is the primary surface and cannot be
    disabled. Omitting a field leaves that preference unchanged.
    """

    telegram: bool | None = None
    email: bool | None = None


class NotificationPreferencesResponse(BaseModel):
    in_app: bool = True
    telegram: bool
    email: bool
    telegram_linked: bool
    telegram_available: bool
    email_available: bool
