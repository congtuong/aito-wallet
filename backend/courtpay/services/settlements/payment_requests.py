"""Asking the debtor to pay: the QR email for one settlement batch.

The batch creation flow already notifies the *creditor* so they can confirm
receipt. This module owns the opposite direction — a creditor (or staff on
their behalf) explicitly sends the debtor the VietQR for the batch. It is
deliberately human-triggered: nothing here runs automatically when a batch is
created, so opening the QR dialog never mails anyone.

Delivery policy is not widened here. A ghost keeps exactly one ``in_app``
entry (``docs/domain/notifications.md``); when the debtor has no deliverable
email the request is refused with a reason the UI can explain, instead of
queueing an entry the worker can never send.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select

from courtpay.config import settings
from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.notifications.preferences import load_member_preferences
from courtpay.shared.roles import is_staff
from courtpay.shared.time import now_naive_utc

#: Outbox row type for "the creditor asked this debtor to pay".
PAYMENT_REQUEST_TYPE = "settlement_payment_requested"

#: One human action per batch inside this window. Enough to survive a
#: double-click or a mistaken retry, small enough that a creditor cannot use
#: the button as a mail bomb.
PAYMENT_REQUEST_COOLDOWN = timedelta(minutes=5)

#: Why the debtor cannot receive the email (stable discriminator for the UI).
REASON_NO_ACCOUNT = "no_account"
REASON_NO_EMAIL = "no_email"
REASON_OPTED_OUT = "opted_out"
REASON_EMAIL_DISABLED = "email_disabled"


class PaymentRequestError(Exception):
    """Base for the refusals the router maps to an HTTP status."""


class PaymentRequestNotFound(PaymentRequestError):
    """The batch does not exist in this tenant."""


class PaymentRequestForbidden(PaymentRequestError):
    """The caller is neither the batch's creditor nor staff."""


class PaymentRequestInvalid(PaymentRequestError):
    """The batch is in a state that cannot be paid by QR."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class EmailNotDeliverable(PaymentRequestError):
    """The debtor has no email the notification pipeline may send to."""

    code = "email_not_deliverable"

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class EmailNotConfigured(PaymentRequestError):
    """SMTP is off in this deployment; nothing could be delivered."""

    code = "email_not_configured"


class NoBankDetails(PaymentRequestError):
    """No account resolves for the creditor, so there is no QR to send."""

    code = "no_bank_details"


class PaymentRequestTooSoon(PaymentRequestError):
    """A request for this batch was already sent inside the cooldown."""

    code = "payment_request_too_soon"


@dataclass(frozen=True)
class PaymentRequestResult:
    """What the caller may report back: queued, and to whom."""

    notification_id: uuid.UUID
    email: str


class SettlementPaymentRequestsMixin:
    """Send the settlement QR to the debtor who has to pay it."""

    async def resolve_debtor_email(
        self, member_id: uuid.UUID | None
    ) -> tuple[str | None, str | None]:
        """The deliverable address, plus why it is missing.

        Reads the same policy the outbox applies: an account is required
        (ghosts are in-app only), the address must exist, the member must
        keep email enabled, and the transport must be configured.
        """
        if member_id is None:
            return None, REASON_NO_ACCOUNT
        preferences = await load_member_preferences(self.session, member_id)
        if not preferences.has_user:
            return None, REASON_NO_ACCOUNT
        if not preferences.email_address:
            return None, REASON_NO_EMAIL
        if not preferences.email:
            return None, REASON_OPTED_OUT
        if not preferences.email_available:
            return None, REASON_EMAIL_DISABLED
        return preferences.email_address, None

    async def request_payment(
        self,
        *,
        tenant_id: uuid.UUID,
        batch_id: uuid.UUID,
        actor_member_id: uuid.UUID,
    ) -> PaymentRequestResult:
        """Queue one QR email to the batch's debtor.

        Raises a :class:`PaymentRequestError` subclass for every refusal; no
        partial state is written because the checks run before ``enqueue``.
        """
        batch = await self.get_batch_for_tenant(batch_id, tenant_id)
        if batch is None:
            raise PaymentRequestNotFound("Settlement batch not found")

        actor = await self.session.get(TenantMember, actor_member_id)
        if (
            actor is None
            or actor.tenant_id != tenant_id
            or actor.archived_at is not None
        ):
            raise PaymentRequestForbidden("Member not found")
        if not (is_staff(actor.role) or batch.to_member_id == actor.id):
            raise PaymentRequestForbidden(
                "Only the creditor or an admin can request this payment"
            )

        if batch.from_member_id is None:
            raise PaymentRequestInvalid("no_debtor", "Settlement has no debtor")
        if batch.status != "pending":
            raise PaymentRequestInvalid(
                "batch_not_pending",
                f"Cannot request payment for a {batch.status} settlement",
            )

        remaining = self._remaining_transfer_amount(batch)
        if remaining <= 0:
            raise PaymentRequestInvalid(
                "nothing_to_pay", "This settlement has nothing left to pay"
            )

        if not (settings.EMAIL_ENABLED and settings.SMTP_HOST):
            raise EmailNotConfigured("Email is not configured")

        email, reason = await self.resolve_debtor_email(batch.from_member_id)
        if email is None:
            raise EmailNotDeliverable(reason or REASON_NO_EMAIL)

        await self._assert_no_recent_request(
            tenant_id=tenant_id,
            batch_id=batch.id,
            member_id=batch.from_member_id,
        )

        qr_payload, bank_details = await self.generate_qr(batch)
        if not qr_payload or not bank_details:
            raise NoBankDetails("The creditor has no bank account to build a QR from")

        creditor = await self.session.get(TenantMember, batch.to_member_id)
        creditor_name = creditor.name if creditor else "Người nhận tiền"

        from courtpay.services.payments.bankqr import settlement_content

        transfer_content = settlement_content(batch.id)
        notification = await NotificationOutbox(self.session).enqueue(
            tenant_id=tenant_id,
            member_id=batch.from_member_id,
            type=PAYMENT_REQUEST_TYPE,
            title="Yêu cầu thanh toán tất toán",
            message=(
                f"{creditor_name} yêu cầu bạn thanh toán {remaining:,} VND "
                f"({batch.transfer_count} khoản)"
            ),
            notif_metadata={
                "batch_id": str(batch.id),
                "amount": remaining,
                "share_amount": remaining,
                "total_amount": batch.total_amount,
                "transfer_count": batch.transfer_count,
                "transfer_content": transfer_content,
                "qr_payload": qr_payload,
                "bank_details": bank_details,
                "counterparty": creditor_name,
                "from_name": creditor_name,
            },
            channels=("in_app", "telegram", "email"),
        )
        return PaymentRequestResult(notification_id=notification.id, email=email)

    async def _assert_no_recent_request(
        self,
        *,
        tenant_id: uuid.UUID,
        batch_id: uuid.UUID,
        member_id: uuid.UUID,
    ) -> None:
        """Refuse a duplicate inside the cooldown for this same batch."""
        stmt = (
            select(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == member_id,
                Notification.type == PAYMENT_REQUEST_TYPE,
            )
            .order_by(Notification.created_at.desc())
            .limit(20)
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        cutoff = now_naive_utc() - PAYMENT_REQUEST_COOLDOWN
        target = str(batch_id)
        for row in rows:
            metadata = row.notif_metadata or {}
            if metadata.get("batch_id") != target:
                continue
            if row.created_at is None or row.created_at >= cutoff:
                raise PaymentRequestTooSoon(
                    "A payment request for this settlement was sent recently"
                )
