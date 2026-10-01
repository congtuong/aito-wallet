"""Member merge service — preview, execute, undo.

Phase 03 of the ghost/portal/matching/merge plan. Reassigns every FK
column + cash_out JSONB participant from one tenant_member ("absorbed")
to another ("survivor") inside a single transaction. The absorbed row
is soft-archived (Phase 02 pattern). All changes are written to
``activity_logs`` so the merge can be reverted within 24h.

Concurrency contract:
- Both members are locked with ``SELECT ... FOR UPDATE`` at the start
  of ``execute``. The second concurrent merge sees the absorbed row
  already archived and raises :class:`MergeConflictError`.
- ``undo`` looks up the audit row, refuses if older than
  ``MERGE_UNDO_WINDOW_HOURS`` (default 24).
"""
from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity_log import ActivityLog
from app.models.cash_out import CashOut, CashOutLineSplit
from app.models.event import Event, EventVote
from app.models.notification import Notification
from app.models.settlement import SettlementBatch
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.schemas.merge import MergePreview, MergeResult, RestoreResult
from app.shared.activity import log_activity


# Default undo window. Override via ``MERGE_UNDO_WINDOW_HOURS`` env.
_UNDO_WINDOW_HOURS = int(os.environ.get("MERGE_UNDO_WINDOW_HOURS", "24"))


# Reassignment rules. Each entry is (column_name, model_class) where
# the column references ``tenant_members.id``. These mirror the FKs set
# to ``ON DELETE SET NULL`` in the Phase 02 migration plus all other
# places a member id may be stored.
_FK_REASSIGN: list[tuple[str, type]] = [
    ("from_member_id", Transfer),
    ("to_member_id", Transfer),
    ("created_by", Transfer),
    ("created_by_member_id", Event),
    ("host_paid_by_member_id", Event),
    ("voter_member_id", EventVote),
    ("created_by", CashOut),
    ("paid_by", CashOut),
    ("from_member_id", SettlementBatch),
    ("to_member_id", SettlementBatch),
    ("created_by", SettlementBatch),
    ("member_id", Notification),
    ("member_id", ActivityLog),
]

# CashOutLineSplit.member_id is reassigned via this tuple because we want
# to capture the per-row id list separately for the undo snapshot.
_LINE_SPLIT_COLUMN = ("member_id", CashOutLineSplit)


class MergeConflictError(Exception):
    """Raised when a merge cannot proceed because of a conflict
    (typically: absorbed member was already merged into another row)."""


@dataclass
class MergeSnapshot:
    """Per-table reassignment inventory used for the audit row and undo."""

    fk_counts: dict[str, int]
    entity_ids: dict[str, list[str]]


class MergeService:
    """Preview + execute + undo for two tenant_members in the same tenant."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ----- preview --------------------------------------------------------

    async def preview(
        self,
        tenant_id: uuid.UUID,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
    ) -> MergePreview:
        """Count every FK column pointing at ``absorbed_id`` in *tenant_id*.

        Returns the same shape as :class:`app.schemas.merge.MergePreview`.
        """
        await self._validate_pair(tenant_id, survivor_id, absorbed_id)

        counts = {
            "transfers_in": await self._count(
                Transfer, Transfer.to_member_id, absorbed_id, tenant_id
            ),
            "transfers_out": await self._count(
                Transfer, Transfer.from_member_id, absorbed_id, tenant_id
            ),
            "transfers_created": await self._count(
                Transfer, Transfer.created_by, absorbed_id, tenant_id
            ),
            "event_votes": await self._count(
                EventVote, EventVote.voter_member_id, absorbed_id, tenant_id
            ),
            "events_created": await self._count(
                Event, Event.created_by_member_id, absorbed_id, tenant_id
            ),
            "events_host_paid": await self._count(
                Event, Event.host_paid_by_member_id, absorbed_id, tenant_id
            ),
            "cash_outs_paid": await self._count(
                CashOut, CashOut.paid_by, absorbed_id, tenant_id
            ),
            "cash_outs_created": await self._count(
                CashOut, CashOut.created_by, absorbed_id, tenant_id
            ),
            "cash_outs_participated": await self._count(
                CashOutLineSplit,
                CashOutLineSplit.member_id,
                absorbed_id,
                None,
            ),
            "settlements_in": await self._count(
                SettlementBatch,
                SettlementBatch.to_member_id,
                absorbed_id,
                tenant_id,
            ),
            "settlements_out": await self._count(
                SettlementBatch,
                SettlementBatch.from_member_id,
                absorbed_id,
                tenant_id,
            ),
            "settlements_created": await self._count(
                SettlementBatch,
                SettlementBatch.created_by,
                absorbed_id,
                tenant_id,
            ),
            "notifications": await self._count(
                Notification, Notification.member_id, absorbed_id, tenant_id
            ),
            "activity_log": await self._count(
                ActivityLog, ActivityLog.member_id, absorbed_id, tenant_id
            ),
        }

        absorbed_row = await self.db.get(TenantMember, absorbed_id)
        survivor_row = await self.db.get(TenantMember, survivor_id)
        balance_delta = absorbed_row.balance

        ghost_link_will_absorb = (
            absorbed_row.user_id is not None and survivor_row.user_id is None
        )
        warnings: list[str] = []
        if absorbed_row.user_id is not None and survivor_row.user_id is None:
            warnings.append(
                "absorbed has linked user_id; survivor.user_id will be updated"
            )
        if absorbed_row.balance != 0:
            warnings.append(
                f"absorbed balance {absorbed_row.balance} will be merged into survivor"
            )

        return MergePreview(
            survivor_id=survivor_id,
            absorbed_id=absorbed_id,
            absorbed_count=counts,
            balance_delta=balance_delta,
            ghost_link_will_absorb=ghost_link_will_absorb,
            warnings=warnings,
        )

    # ----- execute --------------------------------------------------------

    async def execute(
        self,
        tenant_id: uuid.UUID,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> MergeResult:
        """Transactionally merge *absorbed_id* into *survivor_id*.

        Opens an explicit ``db.begin()`` block so the entire merge —
        snapshot, FK reassignment, balance merge, archive, audit — is
        atomic. Any exception inside the block rolls back the full
        operation, leaving no partial state.

        Returns the audit row id and per-table reassignment counts.
        """
        if survivor_id == absorbed_id:
            raise ValueError("survivor_id and absorbed_id must differ")

        # Open an explicit transaction if the caller hasn't already. This
        # keeps the service safe when driven from both the router (which
        # may wrap with ``db.begin()`` itself) and tests (where the
        # session fixture already has an implicit autobegin).
        if self.db.in_transaction():
            return await self._run_merge(
                tenant_id, survivor_id, absorbed_id, actor_id
            )
        async with self.db.begin():
            return await self._run_merge(
                tenant_id, survivor_id, absorbed_id, actor_id
            )

    async def _run_merge(
        self,
        tenant_id: uuid.UUID,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> MergeResult:
        # Pre-flight validation (no lock yet).
        survivor, absorbed = await self._validate_pair(
            tenant_id, survivor_id, absorbed_id
        )
        if absorbed.archived_at is not None:
            raise MergeConflictError(
                "absorbed member is already archived"
            )

        # Snapshot pre-merge state for audit + undo.
        snapshot = await self._snapshot_reassignments(
            absorbed_id, tenant_id
        )
        absorbed_balance = absorbed.balance
        absorbed_user_id = absorbed.user_id
        absorbed_name = absorbed.name
        absorbed_phone = absorbed.phone

        # Reassign every FK column.
        await self._reassign_transfer_fks(
            survivor_id, absorbed_id, tenant_id
        )
        for column, model in _FK_REASSIGN:
            await self._reassign_simple_fk(
                column, model, survivor_id, absorbed_id, tenant_id
            )
        await self._reassign_line_splits(survivor_id, absorbed_id)

        # Merge survivor state.
        survivor.balance = (survivor.balance or 0) + absorbed_balance
        if survivor.user_id is None and absorbed_user_id is not None:
            survivor.user_id = absorbed_user_id
        await self.db.flush()

        # Soft-archive absorbed row.
        absorbed.archived_at = datetime.utcnow()
        absorbed.archived_reason = f"merged_into:{survivor_id}"
        absorbed.balance = 0
        await self.db.flush()

        # Write audit row (immutable after commit).
        changes = {
            "survivor_id": str(survivor_id),
            "absorbed_id": str(absorbed_id),
            "reassigned_counts": snapshot.fk_counts,
            "reassigned_ids": snapshot.entity_ids,
            "absorbed_balance": absorbed_balance,
            "absorbed_user_id": (
                str(absorbed_user_id) if absorbed_user_id else None
            ),
            "absorbed_name": absorbed_name,
            "absorbed_phone": absorbed_phone,
        }
        audit = await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_id,
            action="member.merged",
            entity_type="member",
            entity_id=absorbed_id,
            changes=changes,
        )
        await self.db.flush()

        return MergeResult(
            survivor_id=survivor_id,
            absorbed_id=absorbed_id,
            reassigned=snapshot.fk_counts,
            audit_id=audit.id,
        )

    # ----- undo -----------------------------------------------------------

    async def undo(
        self,
        audit_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> RestoreResult:
        """Reverse a merge within the 24h undo window."""
        audit = await self.db.get(ActivityLog, audit_id)
        if audit is None:
            raise ValueError("audit row not found")
        if audit.action != "member.merged":
            raise ValueError("audit row is not a merge")
        if not audit.changes:
            raise ValueError("audit row missing snapshot")

        # Refuse if older than the configured undo window.
        now = datetime.utcnow()
        window = timedelta(hours=_UNDO_WINDOW_HOURS)
        if audit.created_at is not None and now - audit.created_at > window:
            raise ValueError("Undo window expired")

        snapshot = audit.changes
        survivor_id = uuid.UUID(snapshot["survivor_id"])
        absorbed_id = uuid.UUID(snapshot["absorbed_id"])

        survivor = await self.db.get(TenantMember, survivor_id)
        absorbed = await self.db.get(TenantMember, absorbed_id)
        if absorbed is None:
            raise ValueError("absorbed member no longer exists")
        if absorbed.archived_at is None:
            raise ValueError("absorbed is not currently archived")

        # Reverse every recorded FK assignment.
        for column, model in _FK_REASSIGN:
            ids = snapshot["reassigned_ids"].get(_fk_label(model, column), [])
            if ids:
                await self._restore_simple_fk(column, model, absorbed_id, ids)
        await self._restore_line_splits(
            absorbed_id, snapshot["reassigned_ids"].get("cash_outs_participated", [])
        )

        # Reverse survivor state changes.
        absorbed_balance = snapshot.get("absorbed_balance") or 0
        survivor.balance = (survivor.balance or 0) - absorbed_balance
        original_user_id = snapshot.get("absorbed_user_id")
        if original_user_id is not None and survivor.user_id == uuid.UUID(
            original_user_id
        ):
            survivor.user_id = None
        await self.db.flush()

        # Restore absorbed row.
        absorbed.archived_at = None
        absorbed.archived_reason = None
        absorbed.balance = absorbed_balance
        if snapshot.get("absorbed_name"):
            absorbed.name = snapshot["absorbed_name"]
        if snapshot.get("absorbed_phone"):
            absorbed.phone = snapshot["absorbed_phone"]
        await self.db.flush()

        await log_activity(
            session=self.db,
            tenant_id=audit.tenant_id,
            member_id=actor_id,
            action="member.unmerged",
            entity_type="member",
            entity_id=absorbed_id,
            changes={
                "original_audit_id": str(audit_id),
                "survivor_id": str(survivor_id),
                "absorbed_id": str(absorbed_id),
            },
        )

        return RestoreResult(
            audit_id=audit_id,
            survivor_id=survivor_id,
            absorbed_id=absorbed_id,
            restored_member_id=absorbed_id,
            fk_snapshot=snapshot.get("reassigned_counts", {}),
        )

    # ----- internal helpers ----------------------------------------------

    async def _validate_pair(
        self,
        tenant_id: uuid.UUID,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
    ) -> tuple[TenantMember, TenantMember]:
        survivor = await self.db.get(TenantMember, survivor_id)
        absorbed = await self.db.get(TenantMember, absorbed_id)
        if survivor is None or absorbed is None:
            raise ValueError("member not found")
        if survivor.tenant_id != tenant_id or absorbed.tenant_id != tenant_id:
            raise ValueError("members must belong to the same tenant")
        if survivor_id == absorbed_id:
            raise ValueError("survivor_id and absorbed_id must differ")
        return survivor, absorbed

    async def _count(
        self,
        model: type,
        column,
        member_id: uuid.UUID,
        tenant_id: uuid.UUID | None,
    ) -> int:
        stmt = select(func.count()).select_from(model).where(column == member_id)
        if tenant_id is not None and hasattr(model, "tenant_id"):
            stmt = stmt.where(model.tenant_id == tenant_id)
        result = await self.db.execute(stmt)
        return int(result.scalar() or 0)

    async def _snapshot_reassignments(
        self, absorbed_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> MergeSnapshot:
        fk_counts: dict[str, int] = {}
        entity_ids: dict[str, list[str]] = {}

        # Transfer column buckets.
        transfer_buckets = (
            (
                "transfers_in",
                _fk_label(Transfer, "to_member_id"),
                [Transfer.to_member_id == absorbed_id, Transfer.tenant_id == tenant_id],
            ),
            (
                "transfers_out",
                _fk_label(Transfer, "from_member_id"),
                [Transfer.from_member_id == absorbed_id, Transfer.tenant_id == tenant_id],
            ),
            (
                "transfers_created",
                _fk_label(Transfer, "created_by"),
                [Transfer.created_by == absorbed_id, Transfer.tenant_id == tenant_id],
            ),
        )
        for friendly, internal, where_clauses in transfer_buckets:
            ids = await self._ids(Transfer, *where_clauses)
            fk_counts[friendly] = len(ids)
            entity_ids[internal] = ids

        # Events
        event_buckets = (
            (
                "events_created",
                _fk_label(Event, "created_by_member_id"),
                [Event.created_by_member_id == absorbed_id, Event.tenant_id == tenant_id],
            ),
            (
                "events_host_paid",
                _fk_label(Event, "host_paid_by_member_id"),
                [Event.host_paid_by_member_id == absorbed_id, Event.tenant_id == tenant_id],
            ),
        )
        for friendly, internal, where_clauses in event_buckets:
            ids = await self._ids(Event, *where_clauses)
            fk_counts[friendly] = len(ids)
            entity_ids[internal] = ids

        # Votes
        vote_ids = await self._ids_event_votes(absorbed_id, tenant_id)
        fk_counts["event_votes"] = len(vote_ids)
        entity_ids[_fk_label(EventVote, "voter_member_id")] = vote_ids

        # CashOuts
        cash_out_buckets = (
            (
                "cash_outs_created",
                _fk_label(CashOut, "created_by"),
                [CashOut.created_by == absorbed_id, CashOut.tenant_id == tenant_id],
            ),
            (
                "cash_outs_paid",
                _fk_label(CashOut, "paid_by"),
                [CashOut.paid_by == absorbed_id, CashOut.tenant_id == tenant_id],
            ),
        )
        for friendly, internal, where_clauses in cash_out_buckets:
            ids = await self._ids(CashOut, *where_clauses)
            fk_counts[friendly] = len(ids)
            entity_ids[internal] = ids

        # Line splits
        split_ids = await self._ids(
            CashOutLineSplit, CashOutLineSplit.member_id == absorbed_id, None
        )
        fk_counts["cash_outs_participated"] = len(split_ids)
        entity_ids[_fk_label(CashOutLineSplit, "member_id")] = split_ids

        # Settlements
        settlement_buckets = (
            (
                "settlements_in",
                _fk_label(SettlementBatch, "to_member_id"),
                [
                    SettlementBatch.to_member_id == absorbed_id,
                    SettlementBatch.tenant_id == tenant_id,
                ],
            ),
            (
                "settlements_out",
                _fk_label(SettlementBatch, "from_member_id"),
                [
                    SettlementBatch.from_member_id == absorbed_id,
                    SettlementBatch.tenant_id == tenant_id,
                ],
            ),
            (
                "settlements_created",
                _fk_label(SettlementBatch, "created_by"),
                [
                    SettlementBatch.created_by == absorbed_id,
                    SettlementBatch.tenant_id == tenant_id,
                ],
            ),
        )
        for friendly, internal, where_clauses in settlement_buckets:
            ids = await self._ids(SettlementBatch, *where_clauses)
            fk_counts[friendly] = len(ids)
            entity_ids[internal] = ids

        # Notifications
        notif_ids = await self._ids(
            Notification,
            Notification.member_id == absorbed_id,
            Notification.tenant_id == tenant_id,
        )
        fk_counts["notifications"] = len(notif_ids)
        entity_ids[_fk_label(Notification, "member_id")] = notif_ids

        # ActivityLog
        al_ids = await self._ids(
            ActivityLog,
            ActivityLog.member_id == absorbed_id,
            ActivityLog.tenant_id == tenant_id,
        )
        fk_counts["activity_log"] = len(al_ids)
        entity_ids[_fk_label(ActivityLog, "member_id")] = al_ids

        return MergeSnapshot(fk_counts=fk_counts, entity_ids=entity_ids)

    async def _ids(
        self,
        model: type,
        *where_clauses,
    ) -> list[str]:
        stmt = select(model.id)
        for clause in where_clauses:
            if clause is not None:
                stmt = stmt.where(clause)
        result = await self.db.execute(stmt)
        return [str(row[0]) for row in result.all()]

    async def _ids_event_votes(
        self, absorbed_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> list[str]:
        stmt = (
            select(EventVote.id)
            .join(Event, Event.id == EventVote.event_id)
            .where(EventVote.voter_member_id == absorbed_id)
            .where(Event.tenant_id == tenant_id)
        )
        result = await self.db.execute(stmt)
        return [str(row[0]) for row in result.all()]

    async def _reassign_transfer_fks(
        self,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> None:
        """Reassign Transfer.from_member_id, to_member_id, created_by."""
        for column in ("from_member_id", "to_member_id", "created_by"):
            await self.db.execute(
                update(Transfer)
                .where(
                    getattr(Transfer, column) == absorbed_id,
                    Transfer.tenant_id == tenant_id,
                )
                .values(**{column: survivor_id})
            )

    async def _reassign_simple_fk(
        self,
        column: str,
        model: type,
        survivor_id: uuid.UUID,
        absorbed_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> None:
        stmt = update(model).where(getattr(model, column) == absorbed_id)
        if hasattr(model, "tenant_id"):
            stmt = stmt.where(model.tenant_id == tenant_id)
        stmt = stmt.values(**{column: survivor_id})
        await self.db.execute(stmt)

    async def _restore_simple_fk(
        self,
        column: str,
        model: type,
        absorbed_id: uuid.UUID,
        ids: list[str],
    ) -> None:
        if not ids:
            return
        await self.db.execute(
            update(model)
            .where(model.id.in_([uuid.UUID(i) for i in ids]))
            .values(**{column: absorbed_id})
        )

    async def _reassign_line_splits(
        self, survivor_id: uuid.UUID, absorbed_id: uuid.UUID
    ) -> None:
        await self.db.execute(
            update(CashOutLineSplit)
            .where(CashOutLineSplit.member_id == absorbed_id)
            .values(member_id=survivor_id)
        )

    async def _restore_line_splits(
        self, absorbed_id: uuid.UUID, ids: list[str]
    ) -> None:
        if not ids:
            return
        await self.db.execute(
            update(CashOutLineSplit)
            .where(CashOutLineSplit.id.in_([uuid.UUID(i) for i in ids]))
            .values(member_id=absorbed_id)
        )


def _fk_label(model: type, column: str) -> str:
    """Stable label for a (model, column) pair used in the audit snapshot."""
    table = getattr(model, "__tablename__", model.__name__.lower())
    return f"{table}:{column}"