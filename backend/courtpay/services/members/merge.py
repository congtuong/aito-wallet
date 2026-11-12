"""Admin member merge: move every reference, then archive the source.

A ghost row and the account row that should have claimed it can coexist:
the phone was optional, different, or the ghost had no phone. This is the
manual safety net. The target is the surviving row; the source is
archived with ``archived_reason="merged_into:<target>"``.

The operation is intentionally conservative:

- two different user accounts cannot be merged (that is an account
  merge, not a member merge);
- a pending transfer between the two rows becomes a self-transfer, so it
  is cancelled rather than left as "X owes X";
- duplicate event votes are deduplicated (the target's vote wins);
- duplicate line-item splits are summed and the source split's transfers
  are repointed, so the merged member's share is not double-counted;
- balances are recalculated from the surviving transfer graph.

Everything runs in the caller's transaction.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, or_, select, update

from courtpay.models.activity_log import ActivityLog
from courtpay.models.agents import AgentSession
from courtpay.models.cash_out import CashOut, CashOutLineSplit
from courtpay.models.cash_out_note import CashOutNote
from courtpay.models.event import Event, EventVote
from courtpay.models.notification import Notification
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.shared.activity import log_activity
from courtpay.shared.time import now_naive_utc

ROLE_RANK = {
    "owner": 4,
    "tenant_admin": 3,
    "admin": 2,
    "member": 1,
    "guest": 0,
}

OPEN_TRANSFER_STATUSES = ("pending", "progressing", "partially_paid")
OPEN_BATCH_STATUSES = ("pending", "progressing")


class MemberMergeMixin:
    """Merge two member rows of the same tenant. Admin-guarded at the route."""

    async def merge(
        self,
        tenant_id: uuid.UUID,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
        actor_role: str | None = None,
    ) -> TenantMember:
        """Move the source's history into the target and archive the source.

        The merge carries the stronger role onto the survivor, so merging a
        row that holds owner access is an ownership grant: only an owner may
        do it. Otherwise an admin could fold the owner into a ghost they
        control and inherit the tenant.
        """
        source, target = await self._load_merge_pair(tenant_id, source_id, target_id)
        if actor_role is not None and actor_role != "owner":
            if source.role in ("owner", "tenant_admin") or target.role in (
                "owner",
                "tenant_admin",
            ):
                raise ValueError("Only an owner can merge a member with owner access")
        account = self._merge_account_and_role(source, target)
        phone_moved = await self._move_phone(tenant_id, source, target)
        email_moved = await self._move_email(tenant_id, source, target)

        transfers = await self._move_transfers(source.id, target.id)
        batches = await self._move_settlement_batches(source.id, target.id)
        splits = await self._move_line_splits(source.id, target.id)
        votes = await self._move_event_votes(source, target)
        await self._move_simple_references(source.id, target.id)

        self._archive_source(source, target)
        await self.db.flush()

        await recalculate(self.db, target.id)
        await recalculate(self.db, source.id)

        await self._audit_merge(
            tenant_id=tenant_id,
            actor_id=actor_id or target.id,
            source=source,
            target=target,
            account=account,
            phone_moved=phone_moved,
            email_moved=email_moved,
            transfers=transfers,
            batches=batches,
            splits=splits,
            votes=votes,
        )
        return target

    async def _load_merge_pair(
        self,
        tenant_id: uuid.UUID,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> tuple[TenantMember, TenantMember]:
        """Load both rows, both active and in this tenant."""
        if source_id == target_id:
            raise ValueError("Cannot merge a member into itself")

        source = await self._get_merge_member(tenant_id, source_id, "Source")
        target = await self._get_merge_member(tenant_id, target_id, "Target")
        if source.archived_at is not None:
            raise ValueError("Source member is already archived")
        if target.archived_at is not None:
            raise ValueError("Target member is archived")
        return source, target

    async def _get_merge_member(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        label: str,
    ) -> TenantMember:
        """One active-or-archived row of this tenant, or a clear error."""
        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
        )
        member = (await self.db.execute(stmt)).scalar_one_or_none()
        if member is None:
            raise ValueError(f"{label} member not found")
        return member

    def _merge_account_and_role(
        self,
        source: TenantMember,
        target: TenantMember,
    ) -> dict[str, Any]:
        """Carry the account link + the stronger role onto the survivor."""
        if (
            source.user_id is not None
            and target.user_id is not None
            and source.user_id != target.user_id
        ):
            raise ValueError(
                "Cannot merge two different user accounts; merge the ghost row instead"
            )

        user_link_moved = False
        if source.user_id is not None and target.user_id is None:
            target.user_id = source.user_id
            user_link_moved = True
        if source.user_id is not None:
            source.user_id = None

        source_role = source.role
        if ROLE_RANK.get(source_role, 0) > ROLE_RANK.get(target.role, 0):
            target.role = source_role

        return {
            "user_link_moved": user_link_moved,
            "source_role": source_role,
            "target_role": target.role,
        }

    async def _move_phone(
        self,
        tenant_id: uuid.UUID,
        source: TenantMember,
        target: TenantMember,
    ) -> bool:
        """Give the survivor the source's phone when it has none and it is free."""
        if not source.phone or target.phone:
            return False

        taken = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.phone == source.phone,
                TenantMember.archived_at.is_(None),
                TenantMember.id.notin_([source.id, target.id]),
            )
        )
        if taken.scalar_one_or_none() is not None:
            return False

        phone = source.phone
        # Release the unique phone on the source before the target claims
        # it: the two UPDATEs may flush in either order.
        source.phone = None
        await self.db.flush()
        target.phone = phone
        return True

    async def _move_email(
        self,
        tenant_id: uuid.UUID,
        source: TenantMember,
        target: TenantMember,
    ) -> bool:
        """Give the survivor the source's email when it has none and it is free."""
        if not source.email or target.email:
            return False

        taken = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                func.lower(TenantMember.email) == source.email,
                TenantMember.archived_at.is_(None),
                TenantMember.id.notin_([source.id, target.id]),
            )
        )
        if taken.scalar_one_or_none() is not None:
            return False

        email = source.email
        # Release the unique email on the source before the target claims it.
        source.email = None
        await self.db.flush()
        target.email = email
        return True

    async def _move_transfers(self, source_id: uuid.UUID, target_id: uuid.UUID) -> dict:
        """Re-point every transfer reference; cancel self-transfers."""
        stmt = select(Transfer).where(
            or_(
                Transfer.from_member_id == source_id,
                Transfer.to_member_id == source_id,
            )
        )
        transfers = list((await self.db.execute(stmt)).scalars().all())

        cancelled = 0
        for transfer in transfers:
            self._reassign_transfer(transfer, source_id, target_id)
            cancelled += self._cancel_self_transfer(transfer, target_id)

        return {"moved": len(transfers), "self_cancelled": cancelled}

    def _reassign_transfer(
        self,
        transfer: Transfer,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> None:
        """Swap every member column on one transfer."""
        if transfer.from_member_id == source_id:
            transfer.from_member_id = target_id
        if transfer.to_member_id == source_id:
            transfer.to_member_id = target_id
        if transfer.created_by == source_id:
            transfer.created_by = target_id
        if transfer.verified_by == source_id:
            transfer.verified_by = target_id

    def _cancel_self_transfer(self, transfer: Transfer, target_id: uuid.UUID) -> int:
        """Cancel a pending transfer that now points at one member twice."""
        if transfer.from_member_id != target_id or transfer.to_member_id != target_id:
            return 0
        if transfer.status not in OPEN_TRANSFER_STATUSES:
            return 0
        transfer.status = "cancelled"
        return 1

    async def _move_settlement_batches(
        self, source_id: uuid.UUID, target_id: uuid.UUID
    ) -> dict:
        """Re-point settlement batches; cancel batches that became self-batches."""
        stmt = select(SettlementBatch).where(
            or_(
                SettlementBatch.from_member_id == source_id,
                SettlementBatch.to_member_id == source_id,
            )
        )
        batches = list((await self.db.execute(stmt)).scalars().all())

        cancelled = 0
        for batch in batches:
            self._reassign_batch(batch, source_id, target_id)
            cancelled += self._cancel_self_batch(batch, target_id)

        return {"moved": len(batches), "self_cancelled": cancelled}

    def _reassign_batch(
        self,
        batch: SettlementBatch,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> None:
        """Swap the member columns on one settlement batch."""
        if batch.from_member_id == source_id:
            batch.from_member_id = target_id
        if batch.to_member_id == source_id:
            batch.to_member_id = target_id
        if batch.created_by == source_id:
            batch.created_by = target_id

    def _cancel_self_batch(self, batch: SettlementBatch, target_id: uuid.UUID) -> int:
        """Cancel a pending batch that now points at one member twice."""
        if batch.from_member_id != target_id or batch.to_member_id != target_id:
            return 0
        if batch.status not in OPEN_BATCH_STATUSES:
            return 0
        batch.status = "cancelled"
        return 1

    async def _move_line_splits(
        self, source_id: uuid.UUID, target_id: uuid.UUID
    ) -> dict:
        """Merge a member's line shares instead of double-counting them."""
        stmt = select(CashOutLineSplit).where(CashOutLineSplit.member_id == source_id)
        splits = list((await self.db.execute(stmt)).scalars().all())

        merged = 0
        moved = 0
        for split in splits:
            target_split = await self._find_target_split(
                split.cash_out_line_item_id, target_id
            )
            if target_split is None:
                split.member_id = target_id
                moved += 1
                continue
            await self._merge_split(split, target_split)
            merged += 1

        return {"moved": moved, "merged": merged}

    async def _find_target_split(
        self,
        line_item_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> CashOutLineSplit | None:
        """The survivor's split on the same line item, when one exists."""
        stmt = select(CashOutLineSplit).where(
            CashOutLineSplit.cash_out_line_item_id == line_item_id,
            CashOutLineSplit.member_id == target_id,
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def _merge_split(
        self,
        split: CashOutLineSplit,
        target_split: CashOutLineSplit,
    ) -> None:
        """Sum the share, repoint its transfers, then drop the source split."""
        target_split.share_amount += split.share_amount
        await self.db.execute(
            update(Transfer)
            .where(Transfer.split_id == split.id)
            .values(split_id=target_split.id)
        )
        # Bulk delete: the ORM's relationship handling would null the
        # already-repointed transfers when the source split goes away.
        await self.db.execute(
            delete(CashOutLineSplit).where(CashOutLineSplit.id == split.id)
        )

    async def _move_event_votes(
        self,
        source: TenantMember,
        target: TenantMember,
    ) -> dict:
        """Move votes; the survivor's existing vote wins on a duplicate."""
        stmt = select(EventVote).where(EventVote.voter_member_id == source.id)
        votes = list((await self.db.execute(stmt)).scalars().all())

        merged = 0
        moved = 0
        for vote in votes:
            existing = await self._existing_vote(vote.event_id, target.id)
            if existing is not None:
                await self.db.delete(vote)
                merged += 1
                continue
            vote.voter_member_id = target.id
            vote.voter_name_snapshot = target.name
            vote.voter_user_id = target.user_id
            moved += 1

        return {"moved": moved, "duplicates_dropped": merged}

    async def _existing_vote(
        self, event_id: uuid.UUID, target_id: uuid.UUID
    ) -> EventVote | None:
        """The survivor's vote on one event, when it already voted."""
        stmt = select(EventVote).where(
            EventVote.event_id == event_id,
            EventVote.voter_member_id == target_id,
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def _move_simple_references(
        self, source_id: uuid.UUID, target_id: uuid.UUID
    ) -> None:
        """Bulk re-point the single-column member references."""
        references: tuple[tuple[Any, tuple[str, ...]], ...] = (
            (CashOut, ("created_by", "paid_by")),
            (RecurringCashOut, ("created_by", "paid_by")),
            (CashOutNote, ("author_member_id",)),
            (Notification, ("member_id",)),
            (ActivityLog, ("member_id",)),
            (Event, ("created_by_member_id", "host_paid_by_member_id")),
            (SettlementBatch, ("created_by",)),
            (AgentSession, ("member_id",)),
        )
        for model, columns in references:
            for column in columns:
                await self.db.execute(
                    update(model)
                    .where(getattr(model, column) == source_id)
                    .values(**{column: target_id})
                )

    def _archive_source(
        self,
        source: TenantMember,
        target: TenantMember,
    ) -> None:
        """Archive the source and strip the credentials that are now gone."""
        source.archived_at = now_naive_utc()
        source.archived_reason = f"merged_into:{target.id}"
        source.auth_version = (source.auth_version or 0) + 1
        source.user_id = None
        source.pin_hash = None
        source.pin_disabled_at = None
        source.balance = 0

    async def _audit_merge(
        self,
        *,
        tenant_id: uuid.UUID,
        actor_id: uuid.UUID,
        source: TenantMember,
        target: TenantMember,
        account: dict,
        phone_moved: bool,
        email_moved: bool,
        transfers: dict,
        batches: dict,
        splits: dict,
        votes: dict,
    ) -> None:
        """Record one audit row describing what the merge moved."""
        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_id,
            action="members_merged",
            entity_type="member",
            entity_id=target.id,
            changes={
                "source_member_id": str(source.id),
                "source_name": source.name,
                "target_member_id": str(target.id),
                "target_name": target.name,
                "phone_moved": phone_moved,
                "email_moved": email_moved,
                **account,
                "transfers": transfers,
                "settlement_batches": batches,
                "line_splits": splits,
                "event_votes": votes,
            },
        )
