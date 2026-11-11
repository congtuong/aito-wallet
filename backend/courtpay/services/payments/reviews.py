"""The payment review flow.

A transfer that needs a second pair of eyes before it is accepted.
"""

import uuid
from courtpay.shared.time import now_utc
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.activity import log_activity


def _authorize_receiver_or_admin(
    transfer: Transfer,
    member,
    member_id: uuid.UUID,
    error_message: str,
) -> None:
    """Allow only the payment receiver or a tenant admin."""
    is_receiver = transfer.to_member_id == member_id
    is_admin = member.role in ("admin", "owner")

    if not is_receiver and not is_admin:
        raise ValueError(error_message)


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

        transfer.status = "progressing"
        await self.db.flush()

        # Create notification for the receiver

        outbox = NotificationOutbox(self.db)

        # Get sender name
        sender = await self.member_repo.get_by_id(requester_id)
        sender_name = sender.name if sender else "Ai đó"

        actions = _build_review_request_actions(transfer)

        await outbox.enqueue(
            tenant_id=transfer.tenant_id,
            member_id=transfer.to_member_id,
            type="transfer_approval",
            title="Yêu cầu xác nhận thanh toán",
            message=f"{sender_name} đã gửi yêu cầu xác nhận thanh toán {transfer.amount:,} VND",
            notif_metadata=actions.to_dict(),
            channels=("in_app", "telegram", "email"),
        )

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return transfer

    async def approve_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        approver_id: uuid.UUID,
    ) -> Transfer:
        transfer = await self._load_approvable_transfer(tenant_id, transfer_id)
        approver = await self._load_approver_or_raise(approver_id, transfer.tenant_id)
        _authorize_approver(transfer, approver, approver_id)

        transfer.status = "completed"
        # A completed debt must carry what was actually settled, or the
        # derived remaining_amount stays at the full amount.
        transfer.paid_amount = transfer.amount
        transfer.verified_by = approver_id
        transfer.completed_at = now_utc()
        await self.db.flush()

        await log_activity(
            self.db,
            transfer.tenant_id,
            approver_id,
            "approved",
            "payment",
            transfer.id,
        )

        await self._recalculate_transfer_members(transfer)

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return transfer

    async def reject_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        rejecter_id: uuid.UUID,
    ) -> Transfer:
        return await self.reject(tenant_id, transfer_id, rejecter_id)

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
        transfer = await self._load_verifiable_transfer(tenant_id, payment_id)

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
    ) -> Transfer:
        transfer = await _load_transfer_or_raise(
            self.transfer_repo,
            tenant_id,
            payment_id,
            f"Payment {payment_id} not found",
        )
        if transfer.status not in ["pending", "progressing"]:
            raise ValueError(f"Cannot reject payment with status: {transfer.status}")

        verifier = await _load_tenant_member_or_raise(
            self.member_repo,
            verifier_member_id,
            transfer.tenant_id,
            "Verifier not found or not in tenant",
        )

        _authorize_receiver_or_admin(
            transfer,
            verifier,
            verifier_member_id,
            "Only the receiver or an admin can reject the payment review",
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
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer

    async def _load_verifiable_transfer(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
    ) -> Transfer:
        """Load a pending top-up transfer that is ready to be verified."""
        transfer = await self.transfer_repo.get_by_id(payment_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError("Payment not found")
        if transfer.status != "pending":
            raise ValueError(f"Cannot verify payment with status: {transfer.status}")
        if transfer.from_member_id is not None:
            raise ValueError("Not a topup transfer")
        return transfer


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
    is_admin = requester.role in ["admin", "owner"]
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
