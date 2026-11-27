"""The payment review flow.

A transfer that needs a second pair of eyes before it is accepted.
"""

import logging
import uuid

from sqlalchemy import select

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.transfers.authorization import (
    assert_can_confirm_transfer,
    assert_can_reject_transfer,
)
from courtpay.services.transfers.locking import load_locked_transfer
from courtpay.shared.activity import log_activity
from courtpay.shared.locks import lock_pair
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.roles import STAFF_ROLES, is_staff
from courtpay.shared.time import now_utc

logger = logging.getLogger(__name__)


class PaymentReviewsMixin:
    """The payment review flow."""

    async def request_review(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        requester_id: uuid.UUID,
    ) -> Transfer:
        transfer = await _load_transfer_or_raise(
            self.transfer_repo,
            tenant_id,
            transfer_id,
            f"Payment {transfer_id} not found",
        )
        if transfer.status != "pending":
            raise ValueError(
                f"Cannot request review for transfer with status: {transfer.status}"
            )

        requester = await _load_tenant_member_or_raise(
            self.member_repo,
            requester_id,
            transfer.tenant_id,
            "Requester not found or not in tenant",
        )

        _authorize_payer_or_admin(transfer, requester, requester_id)

        await self._ensure_topup_confirmer(transfer)

        transfer.status = "progressing"
        await self.db.flush()

        # Get sender name
        sender = await self.member_repo.get_by_id(requester_id)
        sender_name = sender.name if sender else "Ai đó"

        if transfer.from_member_id is None:
            await self._notify_topup_review(transfer, sender_name)
        else:
            await self._notify_debt_review(transfer, sender_name)

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return transfer

    async def _ensure_topup_confirmer(self, transfer: Transfer) -> None:
        """A top-up needs someone other than its depositor to confirm it."""
        if transfer.from_member_id is None and not await self._decidable_staff(
            transfer
        ):
            raise ValueError("Cần một quản trị viên khác xác nhận khoản nộp này")

    async def _notify_debt_review(self, transfer: Transfer, sender_name: str) -> None:
        """Ask the receiver to confirm the payment they should have received."""
        title, message = _review_copy(transfer, sender_name, False)
        await NotificationOutbox(self.db).enqueue(
            tenant_id=transfer.tenant_id,
            member_id=transfer.to_member_id,
            type="transfer_approval",
            title=title,
            message=message,
            notif_metadata=_review_metadata(transfer, sender_name, False),
            channels=("in_app", "telegram", "email"),
        )

    async def _notify_topup_review(self, transfer: Transfer, sender_name: str) -> None:
        """Ask staff to confirm a top-up; tell the payer it is waiting."""
        outbox = NotificationOutbox(self.db)
        staff = await self._decidable_staff(transfer)
        depositor = await self.member_repo.get_by_id(transfer.to_member_id)
        depositor_name = depositor.name if depositor else "Ai đó"
        if not staff:
            logger.info(
                "No linked staff for top-up review %s in tenant %s",
                transfer.id,
                transfer.tenant_id,
            )
        actions = _build_review_request_actions(transfer).to_dict()
        title, message = _review_copy(
            transfer, sender_name, True, for_staff=True, depositor_name=depositor_name
        )
        for member in staff:
            metadata = _review_metadata(
                transfer, sender_name, True, depositor_name=depositor_name
            )
            metadata["can_decide"] = True
            metadata.update(actions)
            await outbox.enqueue(
                tenant_id=transfer.tenant_id,
                member_id=member.id,
                type="transfer_approval",
                title=title,
                message=message,
                notif_metadata=metadata,
                channels=("in_app", "telegram", "email"),
            )
        info_title, info_message = _review_copy(
            transfer, sender_name, True, for_staff=False
        )
        await outbox.enqueue(
            tenant_id=transfer.tenant_id,
            member_id=transfer.to_member_id,
            type="transfer_topup_submitted",
            title=info_title,
            message=info_message,
            notif_metadata=_review_metadata(
                transfer, sender_name, True, depositor_name=depositor_name
            ),
            channels=("in_app", "telegram", "email"),
        )

    async def _decidable_staff(self, transfer: Transfer) -> list[TenantMember]:
        """Staff who may confirm this top-up; the depositor is excluded."""
        return [
            member
            for member in await self._staff_members(transfer.tenant_id)
            if member.id != transfer.to_member_id
        ]

    async def _staff_members(self, tenant_id: uuid.UUID) -> list[TenantMember]:
        """Staff who can decide a top-up and have an account to notify."""
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.role.in_(STAFF_ROLES),
            TenantMember.archived_at.is_(None),
            TenantMember.user_id.isnot(None),
        )
        return list((await self.db.execute(stmt)).scalars())

    async def approve_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        approver_id: uuid.UUID,
        notification_id: uuid.UUID | None = None,
    ) -> Transfer:
        """Confirm one payment through the shared settlement engine.

        The engine owns the lock order, the topup rule and the batch
        reconciliation; this method only resolves the actor.
        """
        meta = await self.transfer_repo.get_by_id(transfer_id)
        if not meta or meta.tenant_id != tenant_id:
            raise ValueError("Payment not found")
        approver = await self._load_approver_or_raise(approver_id, tenant_id)

        from courtpay.services.settlements.port import confirm_receipt

        transfer = await confirm_receipt(
            self.db,
            approver,
            transfer_id=transfer_id,
            notification_id=notification_id,
        )
        await self._recalculate_transfer_members(transfer)
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer

    async def reject_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        rejecter_id: uuid.UUID,
        notification_id: uuid.UUID | None = None,
    ) -> Transfer:
        return await self.reject(
            tenant_id, transfer_id, rejecter_id, notification_id=notification_id
        )

    async def _load_approvable_transfer(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
    ) -> Transfer:
        """Load a progressing transfer in the tenant that is ready for approval."""
        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError(f"Payment {transfer_id} not found")
        if transfer.status != "progressing":
            raise ValueError(f"Cannot approve transfer with status: {transfer.status}")
        return transfer

    async def _load_approver_or_raise(
        self,
        approver_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> TenantMember:
        """Load the approver, raising when not found or out of tenant."""
        approver = await self.member_repo.get_by_id(approver_id)
        if not approver or approver.tenant_id != tenant_id:
            raise ValueError("Approver not found or not in tenant")
        return approver

    async def _recalculate_transfer_members(self, transfer: Transfer) -> None:
        """Refresh the balance of both sides of a member-to-member transfer."""
        await recalculate(self.db, transfer.to_member_id)
        if transfer.from_member_id:
            await recalculate(self.db, transfer.from_member_id)

    async def verify(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
    ) -> Transfer:
        """Verify a pending top-up, serialised against every pair writer.

        The load must happen under the pair lock: two staff verifying at
        once would both read ``pending`` and both write the activity row.
        The amount is assigned, not added, so the money was never at risk —
        the log and the cache invalidation were.
        """
        meta = await self.transfer_repo.get_by_id(payment_id)
        if not meta or meta.tenant_id != tenant_id:
            raise ValueError("Payment not found")
        await lock_pair(self.db, meta.tenant_id, meta.from_member_id, meta.to_member_id)

        transfer = await load_locked_transfer(self.db, payment_id)
        if transfer is None or transfer.tenant_id != tenant_id:
            raise ValueError("Payment not found")
        if transfer.status != "pending":
            raise ValueError(f"Cannot verify payment with status: {transfer.status}")
        if transfer.from_member_id is not None:
            raise ValueError("Not a topup transfer")

        verifier = await self._load_approver_or_raise(verifier_member_id, tenant_id)
        assert_can_confirm_transfer(transfer, verifier, verifier_member_id)

        transfer.status = "completed"
        transfer.paid_amount = transfer.amount
        transfer.verified_by = verifier_member_id
        transfer.completed_at = now_utc()
        await self.db.flush()

        await log_activity(
            self.db,
            tenant_id,
            verifier_member_id,
            "verified",
            "payment",
            transfer.id,
        )
        await recalculate(self.db, transfer.to_member_id)
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer

    async def reject(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
        notification_id: uuid.UUID | None = None,
    ) -> Transfer:
        meta = await self.transfer_repo.get_by_id(payment_id)
        if not meta or meta.tenant_id != tenant_id:
            raise ValueError(f"Payment {payment_id} not found")
        await lock_pair(self.db, meta.tenant_id, meta.from_member_id, meta.to_member_id)

        transfer = await load_locked_transfer(self.db, payment_id)
        if transfer is None or transfer.tenant_id != tenant_id:
            raise ValueError(f"Payment {payment_id} not found")
        if transfer.status not in ["pending", "progressing"]:
            raise ValueError(f"Cannot reject payment with status: {transfer.status}")

        verifier = await _load_tenant_member_or_raise(
            self.member_repo,
            verifier_member_id,
            transfer.tenant_id,
            "Verifier not found or not in tenant",
        )
        assert_can_reject_transfer(transfer, verifier, verifier_member_id)

        from courtpay.services.notifications.actions.store import (
            guard_notification_action,
        )

        if notification_id is not None:
            await guard_notification_action(
                self.db,
                notification_id=notification_id,
                member_id=verifier_member_id,
                target_type="transfer",
                target_id=transfer.id,
            )

        # Refusing a payment *claim* is not the same as voiding the money.
        # A top-up request the receiver declines is gone for good; a debt the
        # payer claims to have paid is still owed when the receiver says the
        # money never arrived, so it returns to ``pending``. Marking a debt
        # "rejected" used to drop it from balances, from every debt list, and
        # from the finance feed — the charge simply vanished.
        transfer.status = "rejected" if transfer.from_member_id is None else "pending"
        if transfer.from_member_id is None:
            transfer.verified_by = verifier_member_id
        await self.db.flush()

        await log_activity(
            self.db,
            transfer.tenant_id,
            verifier_member_id,
            "rejected",
            "payment",
            transfer.id,
        )
        from courtpay.services.notifications.actions.store import settle_for_member

        await settle_for_member(self.db, verifier_member_id, "transfer", transfer.id)
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer


def _review_copy(
    transfer: Transfer,
    sender_name: str,
    is_topup: bool,
    *,
    for_staff: bool = False,
    depositor_name: str | None = None,
) -> tuple[str, str]:
    """The title/message for the recipient: staff decide a top-up."""
    if is_topup and for_staff:
        who = f" của {depositor_name}" if depositor_name else ""
        return (
            "Xác nhận khoản nộp",
            f"Khoản nộp {transfer.amount:,} VND{who} đang chờ bạn xác nhận.",
        )
    if is_topup:
        return (
            "Khoản nộp đã gửi",
            f"Khoản nộp {transfer.amount:,} VND đang chờ quản trị viên xác nhận.",
        )
    return (
        "Yêu cầu xác nhận thanh toán",
        f"{sender_name} đã gửi yêu cầu xác nhận thanh toán {transfer.amount:,} VND",
    )


def _review_metadata(
    transfer: Transfer,
    sender_name: str,
    is_topup: bool,
    depositor_name: str | None = None,
) -> dict:
    """The notification context; staff top-ups add their actions afterwards."""
    metadata = {} if is_topup else _build_review_request_actions(transfer).to_dict()
    metadata["payment_id"] = str(transfer.id)
    metadata["amount"] = transfer.amount
    metadata["sender_name"] = sender_name
    metadata["transfer_kind"] = "topup" if is_topup else "debt"
    if depositor_name:
        metadata["depositor_name"] = depositor_name
    return metadata


def _build_review_request_actions(transfer: Transfer):
    """The approve / reject buttons carried by a review-request notification."""
    from courtpay.services.notifications.actions import (
        NotificationAction,
        NotificationMetadata,
    )

    return NotificationMetadata(
        actions=[
            NotificationAction(
                id="approve",
                label="Chấp nhận",
                url=f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/approve",
                method="POST",
                variant="primary",
            ),
            NotificationAction(
                id="reject",
                label="Từ chối",
                url=f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/reject",
                method="POST",
                variant="destructive",
            ),
        ]
    )


async def _load_transfer_or_raise(
    transfer_repo: SQLAlchemyRepository,
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    error_message: str,
) -> Transfer:
    """Load a transfer scoped to the tenant, raising when not found."""
    transfer = await transfer_repo.get_by_id(transfer_id)
    if not transfer or transfer.tenant_id != tenant_id:
        raise ValueError(error_message)
    return transfer


async def _load_tenant_member_or_raise(
    member_repo: SQLAlchemyRepository,
    member_id: uuid.UUID,
    tenant_id: uuid.UUID,
    error_message: str,
) -> TenantMember:
    """Load a tenant member, raising when not found or out of tenant."""
    member = await member_repo.get_by_id(member_id)
    if not member or member.tenant_id != tenant_id:
        raise ValueError(error_message)
    return member


def _authorize_payer_or_admin(
    transfer: Transfer,
    requester: TenantMember,
    requester_id: uuid.UUID,
) -> None:
    """Allow only the payer of the transfer or a tenant admin."""
    is_admin = is_staff(requester.role)
    is_topup = transfer.from_member_id is None
    payer_id = transfer.to_member_id if is_topup else transfer.from_member_id
    if payer_id != requester_id and not is_admin:
        raise ValueError("Only the payer or an admin can request a payment review")


def _authorize_approver(
    transfer: Transfer,
    approver: TenantMember,
    approver_id: uuid.UUID,
) -> None:
    """Allow only the payment receiver or a tenant admin to approve.

    A topup has no sender: ``to_member_id`` is the member who paid money *into*
    the group, so for a topup that same id is the payer, not the receiver. A
    payer must never confirm their own cash — the group's collection authority
    (an admin/owner) does.
    """
    is_admin = approver.role in ["admin", "owner"]

    if transfer.from_member_id is None:
        if not is_admin:
            raise ValueError("Only an admin can confirm a topup payment")
        return

    is_receiver = transfer.to_member_id == approver_id
    if not is_receiver and not is_admin:
        raise ValueError("Only the receiver or an admin can approve the payment review")
