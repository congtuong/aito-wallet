"""Participant approval for a pending cash-out.

A cash-out is created ``pending_approval`` and only the close path — the
one that creates settlement transfers and moves balances — is gated.
Voters are the members with a non-zero share; a strict majority
(``n // 2 + 1``) approves or rejects. Admins/owners can override a
deadlock, and the override is audited.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from courtpay.models.cash_out import CashOut, CashOutApproval
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.transfers.port import SqlTransferReads
from courtpay.shared.roles import is_staff
from courtpay.shared.activity import log_activity
from courtpay.shared.time import now_utc

DECISIONS = {"approve", "reject"}


class CashOutApprovalMixin:
    """The approval gate of a cash-out."""

    async def _lock_cash_out(self, cash_out_id: uuid.UUID) -> None:
        """Serialise votes on one cash-out (the row lock is held to commit)."""
        await self.session.execute(
            select(CashOut.id).where(CashOut.id == cash_out_id).with_for_update()
        )

    async def _member_is_admin(self, member_id: uuid.UUID | None) -> bool:
        if member_id is None:
            return False
        member = await self.session.get(TenantMember, member_id)
        return bool(member and is_staff(member.role))

    async def _has_sole_payer_voters(self, cash_out: CashOut) -> bool:
        """True when nobody but the payer has a share (nothing to approve)."""
        voters = set(cash_out.voter_ids)
        return not voters or voters == {cash_out.paid_by}

    async def cast_vote(
        self,
        cash_out_id: uuid.UUID,
        member_id: uuid.UUID,
        decision: str,
        notification_id: uuid.UUID | None = None,
    ) -> CashOut:
        """Record one participant's decision, closing/cancelling on majority."""
        if decision not in DECISIONS:
            raise ValueError("Decision must be 'approve' or 'reject'")

        await self._lock_cash_out(cash_out_id)
        cash_out = await self._get_with_details(cash_out_id)
        if cash_out is None:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "pending_approval":
            raise ValueError(
                f"Cannot vote on a cash out with status: {cash_out.status}"
            )
        if member_id not in set(cash_out.voter_ids):
            raise ValueError("Only participants of this cash out can vote")

        from courtpay.services.notifications.actions.store import (
            guard_notification_action,
            settle_for_member,
        )

        if notification_id is not None:
            # An inbox card decides once; the cash-out page (no id) may still
            # change a deliberate vote.
            await guard_notification_action(
                self.session,
                notification_id=notification_id,
                member_id=member_id,
                target_type="cash_out",
                target_id=cash_out.id,
            )

        approval = next(
            (row for row in cash_out.approvals if row.member_id == member_id),
            None,
        )
        if approval is None:
            approval = CashOutApproval(
                cash_out_id=cash_out.id,
                member_id=member_id,
                decision=decision,
            )
            cash_out.approvals.append(approval)
        else:
            approval.decision = decision
        await self.session.flush()

        required = cash_out.approvals_required
        if cash_out.approvals_count >= required:
            await self._finalize_close(
                cash_out, actor_member_id=member_id, via="approval"
            )
        elif cash_out.rejections_count >= required:
            await self._cancel_pending(cash_out, actor_member_id=member_id)
        else:
            await log_activity(
                self.session,
                cash_out.tenant_id,
                member_id,
                "approved" if decision == "approve" else "rejected",
                "cash_out",
                cash_out.id,
                {"approvals": cash_out.approvals_count},
            )

        # The vote is recorded through the app, not a link: the inbox must
        # still know the decision was made, or it keeps offering it.
        await settle_for_member(self.session, member_id, "cash_out", cash_out.id)
        return await self._get_with_details(cash_out_id)

    async def close(
        self,
        cash_out_id: uuid.UUID,
        actor_member_id: uuid.UUID | None = None,
    ) -> CashOut:
        """Close a cash out. Pending rows need a majority or an admin.

        The row is locked first, exactly like ``cast_vote``: two admins
        closing the same pending cash-out at once must not both finalize it
        and create a second set of settlement transfers.
        """
        await self._lock_cash_out(cash_out_id)
        cash_out = await self._get_with_details(cash_out_id)
        if cash_out is None:
            raise ValueError(f"Cash out {cash_out_id} not found")

        if cash_out.status == "open":  # legacy pre-approval rows
            return await self._finalize_close(
                cash_out,
                actor_member_id=actor_member_id or cash_out.paid_by,
                via="legacy",
            )

        if cash_out.status != "pending_approval":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        required = cash_out.approvals_required
        if cash_out.approvals_count < required:
            if not await self._member_is_admin(actor_member_id):
                raise ValueError(
                    "Approval required: a majority of participants must approve "
                    "this cash out before it can close"
                )
            via = "override"
        else:
            via = "approval"

        return await self._finalize_close(
            cash_out,
            actor_member_id=actor_member_id or cash_out.paid_by,
            via=via,
        )

    async def _finalize_close(
        self,
        cash_out: CashOut,
        *,
        actor_member_id: uuid.UUID | None,
        via: str,
    ) -> CashOut:
        """The single close path: status, transfers, balances, notifications."""
        if cash_out.status == "closed":
            return cash_out

        cash_out.status = "closed"
        cash_out.closed_at = now_utc()
        await self.session.flush()

        await self._sync_settlement_transfers(cash_out)
        await self._recalculate_affected_members(cash_out)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            actor_member_id or cash_out.paid_by,
            "closed",
            "cash_out",
            cash_out.id,
            {"via": via},
        )

        await self._enqueue_closed_notifications(cash_out)
        await self._revoke_action_links(cash_out)
        await self._clear_tenant_cache(cash_out.tenant_id)
        return cash_out

    async def _cancel_pending(
        self,
        cash_out: CashOut,
        *,
        actor_member_id: uuid.UUID | None,
    ) -> CashOut:
        """Cancel a pending cash out; withdraw any outstanding transfers."""
        transfers = await SqlTransferReads(self.session).list_for_cash_out(cash_out.id)
        self._assert_no_settled_transfers(
            transfers,
            "Cannot cancel a cash out with completed or partially paid settlements",
        )
        self._cancel_pending_transfers(transfers)

        cash_out.status = "cancelled"
        await self.session.flush()
        await self._recalculate_affected_members(cash_out)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            actor_member_id or cash_out.paid_by,
            "cancelled",
            "cash_out",
            cash_out.id,
            {"via": "rejection"},
        )
        await self._revoke_action_links(cash_out)
        await self._clear_tenant_cache(cash_out.tenant_id)
        return cash_out

    async def _enqueue_approval_notifications(self, cash_out: CashOut) -> None:
        """Ask every voter to confirm the cash out."""
        shares = {
            row["member_id"]: row["share_amount"]
            for row in self.get_member_shares(cash_out)
        }
        from courtpay.services.notifications.actions import (
            NotificationAction,
            NotificationMetadata,
        )

        actions = NotificationMetadata(
            actions=[
                NotificationAction(
                    id="approve",
                    label="Xác nhận",
                    url=(
                        f"/api/tenants/{cash_out.tenant_id}/cash-outs/"
                        f"{cash_out.id}/approve"
                    ),
                    method="POST",
                    variant="primary",
                ),
                NotificationAction(
                    id="reject",
                    label="Từ chối",
                    url=(
                        f"/api/tenants/{cash_out.tenant_id}/cash-outs/"
                        f"{cash_out.id}/reject"
                    ),
                    method="POST",
                    variant="destructive",
                ),
            ]
        ).to_dict()
        outbox = NotificationOutbox(self.session)
        voter_ids = cash_out.voter_ids
        payer = (
            await self.session.get(TenantMember, cash_out.paid_by)
            if cash_out.paid_by
            else None
        )
        for member_id in voter_ids:
            share = shares.get(member_id, 0)
            await outbox.enqueue(
                tenant_id=cash_out.tenant_id,
                member_id=member_id,
                type="cash_out_approval",
                title=f"Xác nhận hóa đơn: {cash_out.title}",
                message=(
                    f"Hóa đơn '{cash_out.title}' cần bạn xác nhận phần {share:,} VND."
                ),
                notif_metadata={
                    "cash_out_id": str(cash_out.id),
                    "share_amount": share,
                    "total_amount": cash_out.total_amount,
                    "required_approvals": cash_out.approvals_required,
                    "participant_count": len(voter_ids),
                    **({"payer_name": payer.name} if payer else {}),
                    **actions,
                },
                channels=("in_app", "telegram", "email"),
            )

    async def _revoke_action_links(self, cash_out) -> None:
        """The decision is made: no approval link should still work."""
        from courtpay.services.notifications.actions.store import revoke_for_target

        await revoke_for_target(self.session, "cash_out", cash_out.id)
