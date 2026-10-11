# Design Contract

## 1. Email Sender ABC (`backend/app/services/auth/email_sender.py`)

```python
from abc import ABC, abstractmethod
from email.message import EmailMessage
from app.config import settings
import asyncio, smtplib

class EmailSender(ABC):
    """Abstract base for all email senders. Subclasses implement
    `build_message`; the base owns the SMTP transport + configured check.
    """
    async def is_configured(self) -> bool:
        return bool(settings.EMAIL_ENABLED and settings.SMTP_HOST)

    async def send(self, message: EmailMessage) -> None:
        if not await self.is_configured():
            return  # dev / no-SMTP mode is a no-op
        await asyncio.to_thread(self._send_blocking, message)

    def _send_blocking(self, message: EmailMessage) -> None:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)

    @abstractmethod
    async def build_message(self, *, to_email: str, **ctx) -> EmailMessage: ...

    async def send_to(self, *, to_email: str, **ctx) -> None:
        msg = await self.build_message(to_email=to_email, **ctx)
        msg["From"] = settings.EMAIL_FROM
        await self.send(msg)


class PasswordResetEmailSender(EmailSender):
    async def build_message(self, *, to_email: str, name: str, reset_url: str) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = "Reset your password"
        msg["To"] = to_email
        msg.set_content(
            f"Hello {name},\n\nUse this link to reset your password:\n{reset_url}\n"
        )
        return msg


class VerificationCodeEmailSender(EmailSender):
    async def build_message(
        self, *, to_email: str, name: str, code: str, ttl_minutes: int = 15
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = "Your CourtPay verification code"
        msg["To"] = to_email
        msg.set_content(
            f"Hello {name},\n\n"
            f"Your verification code is: {code}\n"
            f"This code expires in {ttl_minutes} minutes.\n\n"
            f"If you did not request this, ignore this email.\n"
        )
        return msg
```

`backend/app/services/auth/email_service.py` is **deleted** in phase 1; its single concrete class is replaced by `EmailSender` base + 2 subclasses.

## 2. User Model Additions

```python
# backend/app/models/user.py — modifications
class User(Base, BaseMixin):
    # ... existing fields ...
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)  # now nullable for OAuth users
    email_verified_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    email_verification_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email_verification_expires_at: Mapped[datetime | None] = mapped_column(nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(20), default="password")  # "password" | "google" | "microsoft" | ...
    provider_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint("auth_provider", "provider_subject", name="uq_users_auth_provider_subject"),
    )
```

`auth_provider` defaults to `'password'` for legacy + email-verification rows. `provider_subject` is `NULL` for password users. The unique constraint enforces that `(provider, subject)` is unique — OAuth users can't have collisions.

OAuth callback flow (future plan, not in this PR):
- Look up `User` by `(auth_provider, provider_subject)` → if exists, log in (skip code flow).
- Else look up by `email` → if exists with `email_verified_at IS NULL`, link provider identity and mark verified.
- Else create user row with `password_hash = NULL`, `auth_provider`, `provider_subject`, `email_verified_at = NOW()` (provider-asserted).

Storage on the `User` row keeps it in the same transaction as user creation. No separate `EmailVerificationCode` table — keeps migration additive and atomic.

## 3. Verification Service

`backend/app/services/auth/verification_service.py`

```python
class VerificationService:
    def __init__(self, db: AsyncSession, user_repo: SQLAlchemyRepository,
                 code_sender: VerificationCodeEmailSender | None = None):
        ...

    async def send_code(self, *, email: str, name: str) -> None:
        """Generates 6-digit code, stores hash + ttl on a pending user row
        (creates a placeholder User with no password yet if none exists).
        Sends via post_commit hook. Idempotent: always returns 202."""
        ...

    async def verify_code_and_create_user(
        self, *, email: str, password: str, name: str, code: str,
        share_token: str | None = None, tenant_id: uuid.UUID | None = None,
        pin: str | None = None,
    ) -> tuple[User, RegisterJoinResult]:
        """Claim code atomically, create user, set email_verified_at = now()."""
        ...
```

**Open-code trade-off (resolved):** `send_code` writes the FULL user row (password hash + verification code hash + ttl) in one shot — no sentinel `__pending__` password. The user already entered password on step1; no defer is needed. `verify_code` just claims the code: `UPDATE users SET email_verified_at = NOW(), email_verification_code_hash = NULL, email_verification_expires_at = NULL WHERE ...`. Cost: stale rows of unverified abandons. Mitigated by `cleanup_unverified_users` ARQ cron (phase 02).

Resend preserves whatever password is currently on the row. If user retypes password on the form, that overwrites via INSERT ... ON CONFLICT DO UPDATE.

**Rate-limit buckets:**

| Action | Limit | Window | Key |
|---|---|---|---|
| `send_code` | 5 | 1 hour | email |
| `resend_code` | 1 | 1 minute | email |
| `register` (legacy, removed) | — | — | — |

`register` bucket removed in phase 2. `send_code` covers the same attack surface at a more useful granularity.

## 4. Routes

```
POST /api/auth/register/send-code
  body: { email, name }
  → 202 { email_sent: true }
  → 429 { detail: "rate_limited" } on too many

POST /api/auth/register/verify-code
  body: { email, name, password, code, share_token?, tenant_id?, pin? }
  → 200 AuthResponse  (sets email_verified_at = NOW())
  → 401 { detail: "code_invalid" } | { detail: "code_expired" } | { detail: "email_taken" }
  → 429 { detail: "rate_limited" }

POST /api/auth/register/resend-code
  body: { email }
  → 202 { email_sent: true }
  → 429 { detail: "rate_limited" }
```

Legacy `POST /api/auth/register` **removed** in phase 2.

## 5. Errors (`backend/app/services/auth/errors.py`)

```python
class EmailNotVerifiedError(Exception):
    """Mapped to HTTP 403 with discriminator `email_not_verified`."""

class CodeInvalidError(Exception):  # → 401 code_invalid
class CodeExpiredError(Exception):  # → 401 code_expired
class CodeRateLimitedError(Exception):  # → 429 rate_limited
class EmailAlreadyRegisteredError(Exception):  # → 401 email_taken (verify-code path)
```

## 6. Frontend Two-Step Wizard

`frontend/app/(auth)/register/page.tsx` — local state machine:

```
step=form → POST /send-code → step=code → POST /verify-code → router.push
```

Step1 fields: name, email, password, optional pin (share flow).
Step2: Base UI `OTPField` 6 digits, auto-submit on complete, "Resend" link with cooldown.

```tsx
import { OTPField } from '@base-ui/react/otp-field'
<OTPField.Root maxLength={6} value={code} onChange={setCode}>
  {Array.from({ length: 6 }).map((_, i) => (
    <OTPField.Input key={i} index={i} />
  ))}
</OTPField.Root>
```

## 7. Banner

`frontend/app/(app)/components/EmailVerificationBanner.tsx` — mounted in `app/(app)/layout.tsx` after `useAuth().user` resolves.

```tsx
{user && !user.email_verified && (
  <EmailVerificationBanner email={user.email} />
)}
```

Banner action: "Resend code" calls `authApi.resendCode(email)`; user navigates to `/verify-email` page (or re-opens modal) to enter the code.

## 8. Test Matrix (per phase)

| Phase | Test type | Scope |
|---|---|---|
| 1 | backend unit | `EmailSender.is_configured` true/false; `VerificationService.send_code` stores hash + ttl; verify_code atomic claim |
| 2 | backend integration | routes via `async_client`; legacy `/register` returns 404; write-guards return 403 |
| 3 | frontend unit | `bun:test` step1 submit → step2 OTP → step3 success; wrong code path |
| 4 | frontend unit | banner renders when `email_verified=false`; absent otherwise; resend cooldown |
| 5 | full | `pytest -x`, `bun test`, `ruff check`, alembic up/down dry-run |