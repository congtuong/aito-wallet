import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.settlement import SettlementBatch
from app.models.tenant_member import TenantMember
from app.schemas.settlement import (
    AllPairsResponse,
    BulkCreateRequest,
    DebtPairResponse,
    NetDebtPairResponse,
    SettlementBatchResponse,
    SettlementConfirmRequest,
    SettlementCreateRequest,
    SettlementQrResponse,
)
from app.services.debt_calculation import DebtCalculationService
from app.services.payments.bankqr import build_bank_qr_payload
from app.services.settlements.service import SettlementService
from app.shared.dependencies import get_tenant_member
from app.tasks.queue import ArqQueue

router = APIRouter(prefix="/api/tenants", tags=["settlements"])


SettlementScope = Annotated[
    str,
    Query(pattern="^(participant|tenant)$"),
]


# --- Endpoints ---


@router.get("/{tenant_id}/settlements/all-pairs", response_model=AllPairsResponse)
async def get_all_pairs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
    member_id: uuid.UUID | None = None,
):
    """Return both debtor-side and creditor-side pairs for a member.

    Defaults to current member. Admins can specify member_id to view another
    member's debts in both directions.
    """
    target_member_id = current_member.id
    if member_id and member_id != current_member.id:
        if current_member.role not in ("admin", "owner"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can view another member's debts",
            )
        target_member_id = member_id

    service = SettlementService(db, queue=ArqQueue())

    # Debtor-side: target owes counterparties
    owed_raw = await service.get_debt_pairs(tenant_id, target_member_id)
    owed = [DebtPairResponse.model_validate(p) for p in owed_raw]

    # Creditor-side: counterparties owe target
    credit_raw = await service.get_credit_pairs(tenant_id, target_member_id)
    # The credit pair's counterparty is `from_member_id` in raw form; flip to
    # the DebtPairResponse convention where the counterparty lives in
    # to_member_id so the frontend can render both sides uniformly.
    owed_by = [
        DebtPairResponse(
            to_member_id=p["counterparty_id"],
            to_member_name=p["counterparty_name"],
            total_amount=p["total_amount"],
            paid_amount=p["paid_amount"],
            remaining_amount=p["remaining_amount"],
            transfer_count=p["transfer_count"],
            transfers=p["transfers"],
        )
        for p in credit_raw
    ]

    return AllPairsResponse(owed=owed, owed_by=owed_by)


@router.get(
    "/{tenant_id}/settlements/debt-pairs", response_model=list[DebtPairResponse]
)
async def get_debt_pairs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
    member_id: uuid.UUID | None = None,
):
    """List aggregated debt pairs for a member.

    Defaults to current member. Admins can specify member_id to view another
    member's debts.
    """
    target_member_id = current_member.id
    if member_id and member_id != current_member.id:
        if current_member.role not in ("admin", "owner"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can view another member's debts",
            )
        target_member_id = member_id

    service = SettlementService(db, queue=ArqQueue())
    return await service.get_debt_pairs(tenant_id, target_member_id)


@router.get(
    "/{tenant_id}/settlements/simplified", response_model=list[NetDebtPairResponse]
)
async def get_simplified_debts(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Return pairwise net debts for the tenant (who pays whom, minimal transactions)."""
    calc = DebtCalculationService(db)
    net_debts = await calc.get_pairwise_net_debts(tenant_id)
    return [
        NetDebtPairResponse(
            from_member_id=d.from_member_id,
            to_member_id=d.to_member_id,
            from_member_name=d.from_member_name,
            to_member_name=d.to_member_name,
            net_amount=d.net_amount,
        )
        for d in net_debts
    ]


@router.get("/{tenant_id}/settlements", response_model=list[SettlementBatchResponse])
async def list_settlements(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
    status: str | None = None,
    scope: SettlementScope = "participant",
):
    """List settlement batches for current participant by default."""
    service = SettlementService(db, queue=ArqQueue())
    member_id = _resolve_settlement_scope_member_id(current_member, scope)
    batches = await service.list_batches(tenant_id, member_id=member_id, status=status)

    responses = []
    for batch in batches:
        resp = _batch_to_response(batch)
        from_member = await db.get(TenantMember, batch.from_member_id)
        to_member = await db.get(TenantMember, batch.to_member_id)
        resp.from_member_name = from_member.name if from_member else ""
        resp.to_member_name = to_member.name if to_member else ""
        responses.append(resp)
    return responses


@router.post("/{tenant_id}/settlements", response_model=SettlementQrResponse)
async def get_or_create_settlement(
    tenant_id: uuid.UUID,
    data: SettlementCreateRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Get or create a settlement batch (idempotent) and generate QR."""
    service = SettlementService(db, queue=ArqQueue())

    from_member_id = current_member.id
    if data.from_member_id and data.from_member_id != current_member.id:
        if current_member.role not in ("admin", "owner"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can create settlements for another member",
            )
        from_member_id = data.from_member_id

    try:
        batch = await service.get_or_create_batch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=data.to_member_id,
            created_by=current_member.id,
            bank_config_id=data.bank_config_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Generate QR
    qr_payload, bank_details = await _generate_qr_for_batch(db, batch)

    return SettlementQrResponse(
        batch=_batch_to_response(batch),
        qr_payload=qr_payload,
        bank_details=bank_details,
    )


@router.post(
    "/{tenant_id}/settlements/bulk-create", response_model=list[SettlementQrResponse]
)
async def bulk_create_settlements(
    tenant_id: uuid.UUID,
    data: BulkCreateRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Create net settlement batches for all pairwise net debts.

    - scope="self": only create batches where current member is the debtor.
    - scope="tenant": admin only, create batches for all net debts in tenant.
    """
    if data.scope == "tenant":
        _ensure_admin_settlement_scope(current_member)
        member_id = None
    elif data.scope == "self":
        member_id = current_member.id
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="scope must be 'self' or 'tenant'",
        )

    service = SettlementService(db, queue=ArqQueue())
    batches = await service.bulk_create_net_settlements(
        tenant_id=tenant_id,
        member_id=member_id,
        created_by=current_member.id,
        bank_config_id=data.bank_config_id,
    )

    responses = []
    for batch in batches:
        qr_payload, bank_details = await _generate_qr_for_batch(db, batch)
        responses.append(
            SettlementQrResponse(
                batch=_batch_to_response(batch),
                qr_payload=qr_payload,
                bank_details=bank_details,
            )
        )
    return responses


@router.get("/{tenant_id}/settlements/{batch_id}", response_model=SettlementQrResponse)
async def get_settlement(
    tenant_id: uuid.UUID,
    batch_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
    scope: SettlementScope = "participant",
):
    """Get settlement batch details with participant visibility by default."""
    batch = await db.get(SettlementBatch, batch_id)
    if not batch or batch.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Settlement not found"
        )
    _ensure_settlement_batch_visible(batch, current_member, scope)

    qr_payload, bank_details = await _generate_qr_for_batch(db, batch)
    batch_resp = _batch_to_response(batch)
    from_member = await db.get(TenantMember, batch.from_member_id)
    to_member = await db.get(TenantMember, batch.to_member_id)
    batch_resp.from_member_name = from_member.name if from_member else ""
    batch_resp.to_member_name = to_member.name if to_member else ""
    return SettlementQrResponse(
        batch=batch_resp,
        qr_payload=qr_payload,
        bank_details=bank_details,
    )


@router.post(
    "/{tenant_id}/settlements/{batch_id}/confirm",
    response_model=SettlementBatchResponse,
)
async def confirm_settlement(
    tenant_id: uuid.UUID,
    batch_id: uuid.UUID,
    data: SettlementConfirmRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Manual confirm settlement (debtor, creditor, or admin)."""
    batch = await db.get(SettlementBatch, batch_id)
    if not batch or batch.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Settlement not found"
        )

    # Either party or admin can manually record a payment
    # (debtor self-marks cash/outside-app payments; creditor confirms receipt)
    is_debtor = batch.from_member_id == current_member.id
    is_creditor = batch.to_member_id == current_member.id
    is_admin = current_member.role in ("admin", "owner")
    if not (is_debtor or is_creditor or is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the debtor, creditor, or an admin can confirm settlement",
        )

    service = SettlementService(db, queue=ArqQueue())
    try:
        updated = await service.apply_payment(
            batch_id=batch_id,
            amount=data.paid_amount,
        )
        return _batch_to_response(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# --- Helpers ---


async def _generate_qr_for_batch(
    db: AsyncSession,
    batch: SettlementBatch,
) -> tuple[str | None, dict | None]:
    """Generate VietQR EMV for a settlement batch.

    Fallback chain: specific bank_config_id → tenant default → creditor's user bank → any tenant config.
    """
    from app.models.bank_config import BankConfig
    from app.models.user import User
    from sqlalchemy import select

    bank_bin = None
    bank_account_number = None
    bank_account_name = None

    # 1. Specific bank config
    if batch.bank_config_id:
        config = await db.get(BankConfig, batch.bank_config_id)
        if config:
            bank_bin = config.bank_bin
            bank_account_number = config.bank_account_number
            bank_account_name = config.bank_account_name

    # 2. Tenant default bank config
    if not bank_bin:
        stmt = select(BankConfig).where(
            BankConfig.tenant_id == batch.tenant_id,
            BankConfig.is_default.is_(True),
        )
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        if config:
            bank_bin = config.bank_bin
            bank_account_number = config.bank_account_number
            bank_account_name = config.bank_account_name

    # 3. Creditor's (to_member) personal user bank fields
    if not bank_bin:
        member = await db.get(TenantMember, batch.to_member_id)
        if member and member.user_id:
            user = await db.get(User, member.user_id)
            if user and all(
                [user.bank_bin, user.bank_account_number, user.bank_account_name]
            ):
                bank_bin = user.bank_bin
                bank_account_number = user.bank_account_number
                bank_account_name = user.bank_account_name

    # 4. Any tenant bank config
    if not bank_bin:
        stmt = (
            select(BankConfig)
            .where(
                BankConfig.tenant_id == batch.tenant_id,
            )
            .limit(1)
        )
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        if config:
            bank_bin = config.bank_bin
            bank_account_number = config.bank_account_number
            bank_account_name = config.bank_account_name

    if not bank_bin:
        return None, None

    # Compute remaining amount from linked transfers (live sum, not batch.total_amount
    # which can be stale if a transfer was paid outside the batch flow).
    remaining_amount = sum(
        t.remaining_amount
        for t in (batch.transfers or [])
        if t.status in ("pending", "progressing", "partially_paid")
    )
    if remaining_amount <= 0:
        return None, None

    transfer_content = f"STL{batch.id.hex.upper()}"
    qr_payload = build_bank_qr_payload(
        bank_bin,
        bank_account_number,
        remaining_amount,
        transfer_content,
        bank_account_name=bank_account_name,
    )

    bank_details = {
        "bank_bin": bank_bin,
        "bank_account_number": bank_account_number,
        "bank_account_name": bank_account_name,
    }

    return qr_payload, bank_details


def _resolve_settlement_scope_member_id(
    current_member: TenantMember,
    scope: str,
) -> uuid.UUID | None:
    if scope == "tenant":
        _ensure_admin_settlement_scope(current_member)
        return None
    return current_member.id


def _ensure_settlement_batch_visible(
    batch: SettlementBatch,
    current_member: TenantMember,
    scope: str,
) -> None:
    if scope == "tenant":
        _ensure_admin_settlement_scope(current_member)
        return
    if (
        batch.from_member_id != current_member.id
        and batch.to_member_id != current_member.id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Settlement not found",
        )


def _ensure_admin_settlement_scope(current_member: TenantMember) -> None:
    if current_member.role not in ("admin", "owner"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can access tenant-wide settlements",
        )


def _batch_to_response(batch: SettlementBatch) -> SettlementBatchResponse:
    remaining = (
        sum(
            t.remaining_amount
            for t in batch.transfers
            if t.status in ("pending", "progressing", "partially_paid")
        )
        if batch.transfers
        else 0
    )
    return SettlementBatchResponse(
        id=batch.id,
        tenant_id=batch.tenant_id,
        from_member_id=batch.from_member_id,
        to_member_id=batch.to_member_id,
        total_amount=batch.total_amount,
        transfer_count=batch.transfer_count,
        status=batch.status,
        bank_config_id=batch.bank_config_id,
        paid_at=str(batch.paid_at) if batch.paid_at else None,
        created_by=batch.created_by,
        transfer_ids=[t.id for t in batch.transfers] if batch.transfers else [],
        paid_amount=batch.paid_amount,
        remaining_amount=remaining,
    )
