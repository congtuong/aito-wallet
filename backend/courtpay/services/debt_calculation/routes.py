import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.settlement import (
    AllPairsResponse,
    BulkCreateRequest,
    DebtPairResponse,
    NetDebtPairResponse,
    SettlementBatchResponse,
    SettlementConfirmRequest,
    SettlementCreateRequest,
    SettlementPaymentRequestResponse,
    SettlementQrResponse,
)
from courtpay.services.cache.service import RedisCacheService
from courtpay.services.debt_calculation.service import DebtCalculationService
from courtpay.services.payments.bankqr import settlement_content
from courtpay.services.settlements.payment_requests import (
    EmailNotConfigured,
    EmailNotDeliverable,
    NoBankDetails,
    PaymentRequestForbidden,
    PaymentRequestInvalid,
    PaymentRequestNotFound,
    PaymentRequestTooSoon,
)
from courtpay.services.settlements.service import SettlementService
from courtpay.services.transfers.authorization import PermissionDenied
from courtpay.shared.dependencies import get_tenant_member
from courtpay.shared.roles import is_staff
from courtpay.tasks.queue import ArqQueue

router = APIRouter(prefix="/api/tenants", tags=["settlements"])


SettlementScope = Annotated[
    str,
    Query(pattern="^(participant|tenant)$"),
]


def _settlement_service(db: AsyncSession) -> SettlementService:
    """Settlement service with the read-cache dependency the routes need.

    A settlement confirmation changes transfer statuses, so the tenant's
    cached debt summary must be evicted after commit (the service queues it).
    """
    return SettlementService(db, queue=ArqQueue(), cache=RedisCacheService())


# --- Endpoints ---


@router.get("/{tenant_id}/settlements/all-pairs", response_model=AllPairsResponse)
async def get_all_pairs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
    member_id: uuid.UUID | None = None,
):
    """Return both debtor-side and creditor-side pairs for a member.

    Defaults to current member. Admins can specify member_id to view another
    member's debts in both directions.
    """
    target_member_id = _resolve_pairs_target_member_id(current_member, member_id)

    service = _settlement_service(db)

    # Debtor-side: target owes counterparties
    owed_raw = await service.get_debt_pairs(tenant_id, target_member_id)
    owed = [DebtPairResponse.model_validate(p) for p in owed_raw]

    # Creditor-side: counterparties owe target
    credit_raw = await service.get_credit_pairs(tenant_id, target_member_id)
    owed_by = _credit_pairs_to_debt_pair_responses(credit_raw)

    return AllPairsResponse(owed=owed, owed_by=owed_by)


@router.get(
    "/{tenant_id}/settlements/debt-pairs", response_model=list[DebtPairResponse]
)
async def get_debt_pairs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
    member_id: uuid.UUID | None = None,
):
    """List aggregated debt pairs for a member.

    Defaults to current member. Admins can specify member_id to view another
    member's debts.
    """
    target_member_id = _resolve_pairs_target_member_id(current_member, member_id)

    service = _settlement_service(db)
    return await service.get_debt_pairs(tenant_id, target_member_id)


@router.get(
    "/{tenant_id}/settlements/simplified", response_model=list[NetDebtPairResponse]
)
async def get_simplified_debts(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Return pairwise net debts for the tenant (who pays whom, minimal transactions)."""
    calc = DebtCalculationService(db)
    net_debts = await calc.get_pairwise_net_debts(tenant_id)
    if not is_staff(current_member.role):
        # The tenant-wide graph names every pair's amount; a member needs the
        # pairs they are part of, not the whole club's balances.
        net_debts = [
            debt
            for debt in net_debts
            if current_member.id in (debt.from_member_id, debt.to_member_id)
        ]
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
    db: AsyncSession = Depends(get_db, scope="function"),
    status: str | None = None,
    scope: SettlementScope = "participant",
):
    """List settlement batches for current participant by default."""
    service = _settlement_service(db)
    member_id = _resolve_settlement_scope_member_id(current_member, scope)
    rows = await service.list_batches_with_member_names(
        tenant_id, member_id=member_id, status=status
    )
    responses = []
    for batch, from_name, to_name in rows:
        resp = _batch_to_response(batch)
        resp.from_member_name = from_name
        resp.to_member_name = to_name
        responses.append(resp)
    return responses


@router.post("/{tenant_id}/settlements", response_model=SettlementQrResponse)
async def get_or_create_settlement(
    tenant_id: uuid.UUID,
    data: SettlementCreateRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Get or create a settlement batch (idempotent) and generate QR.

    ``net=true`` collapses both directions between the pair first: if B owes
    A 60k and A owes B 20k, the QR is for B -> A 40k, not either gross side.
    """
    service = _settlement_service(db)

    if data.net:
        net_debts = await DebtCalculationService(db).get_pairwise_net_debts(tenant_id)
        pair = next(
            (
                debt
                for debt in net_debts
                if {debt.from_member_id, debt.to_member_id}
                == {data.from_member_id or current_member.id, data.to_member_id}
            ),
            None,
        )
        if pair is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No net debt between these members",
            )
        if current_member.id not in (
            pair.from_member_id,
            pair.to_member_id,
        ) and not is_staff(current_member.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the pair's members or an admin can settle this debt",
            )
        try:
            batch = await service.create_net_settlement(
                tenant_id=tenant_id,
                from_member_id=pair.from_member_id,
                to_member_id=pair.to_member_id,
                net_amount=pair.net_amount,
                created_by=current_member.id,
                bank_config_id=data.bank_config_id,
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    else:
        from_member_id = current_member.id
        if data.from_member_id and data.from_member_id != current_member.id:
            # A payer settles their own debt. A payee may also generate the QR
            # for the person who owes them, so a creditor can show it without
            # an admin. Anyone else needs admin rights.
            is_admin = is_staff(current_member.role)
            is_payee = data.to_member_id == current_member.id
            if not is_admin and not is_payee:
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

    qr_payload, bank_details = await service.generate_qr(batch)
    debtor_email, debtor_email_reason = await service.resolve_debtor_email(
        batch.from_member_id
    )
    return SettlementQrResponse(
        batch=await _batch_response_with_names(service, tenant_id, batch),
        qr_payload=qr_payload,
        transfer_content=settlement_content(batch.id),
        bank_details=bank_details,
        debtor_email=debtor_email,
        debtor_email_reason=debtor_email_reason,
    )


@router.post(
    "/{tenant_id}/settlements/bulk-create", response_model=list[SettlementQrResponse]
)
async def bulk_create_settlements(
    tenant_id: uuid.UUID,
    data: BulkCreateRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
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

    service = _settlement_service(db)
    batches = await service.bulk_create_net_settlements(
        tenant_id=tenant_id,
        member_id=member_id,
        created_by=current_member.id,
        bank_config_id=data.bank_config_id,
    )

    responses = []
    for batch in batches:
        qr_payload, bank_details = await service.generate_qr(batch)
        responses.append(
            SettlementQrResponse(
                batch=await _batch_response_with_names(service, tenant_id, batch),
                qr_payload=qr_payload,
                transfer_content=settlement_content(batch.id),
                bank_details=bank_details,
            )
        )
    return responses


@router.get("/{tenant_id}/settlements/{batch_id}", response_model=SettlementQrResponse)
async def get_settlement(
    tenant_id: uuid.UUID,
    batch_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
    scope: SettlementScope = "participant",
):
    """Get settlement batch details with participant visibility by default."""
    service = _settlement_service(db)
    triple = await service.get_batch_with_members(batch_id, tenant_id)
    if triple is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Settlement not found"
        )
    batch, from_member, to_member = triple
    _ensure_settlement_batch_visible(batch, current_member, scope)

    qr_payload, bank_details = await service.generate_qr(batch)
    batch_resp = _batch_to_response(batch)
    batch_resp.from_member_name = from_member.name if from_member else ""
    batch_resp.to_member_name = to_member.name if to_member else ""
    debtor_email, debtor_email_reason = await service.resolve_debtor_email(
        batch.from_member_id
    )
    return SettlementQrResponse(
        batch=batch_resp,
        qr_payload=qr_payload,
        transfer_content=settlement_content(batch.id),
        bank_details=bank_details,
        debtor_email=debtor_email,
        debtor_email_reason=debtor_email_reason,
    )


@router.post(
    "/{tenant_id}/settlements/{batch_id}/request-payment",
    response_model=SettlementPaymentRequestResponse,
)
async def request_settlement_payment(
    tenant_id: uuid.UUID,
    batch_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Email the debtor the QR for this settlement (creditor or staff).

    Human-triggered on purpose: creating a batch notifies the creditor, never
    the debtor, so opening the QR dialog cannot mail anybody.
    """
    service = _settlement_service(db)
    try:
        result = await service.request_payment(
            tenant_id=tenant_id,
            batch_id=batch_id,
            actor_member_id=current_member.id,
        )
    except PaymentRequestNotFound as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PaymentRequestForbidden as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except EmailNotConfigured as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        )
    except EmailNotDeliverable as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": exc.reason},
        )
    except (NoBankDetails, PaymentRequestTooSoon) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": str(exc)},
        )
    except PaymentRequestInvalid as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": exc.message},
        )

    batch = await service.get_batch_for_tenant(batch_id, tenant_id)
    remaining = _batch_remaining_amount(batch) if batch else 0
    return SettlementPaymentRequestResponse(
        email=result.email,
        remaining_amount=remaining,
        transfer_count=batch.transfer_count if batch else 0,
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
    db: AsyncSession = Depends(get_db, scope="function"),
    notification_id: uuid.UUID | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    """Manual confirm settlement (creditor, or an admin)."""
    service = _settlement_service(db)
    batch = await service.get_batch_for_tenant(batch_id, tenant_id)
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Settlement not found"
        )

    # A creditor (or an admin acting for the group) records money that
    # actually arrived. The service owns the rule: who may confirm, the lock
    # order, and refusing an amount above what is still owed.
    try:
        updated = await service.confirm_receipt(
            current_member,
            batch_id=batch_id,
            amount=data.paid_amount,
            notification_id=notification_id,
            idempotency_key=idempotency_key,
        )
        return await _batch_response_with_names(service, tenant_id, updated)
    except PermissionDenied as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/{tenant_id}/settlements/{batch_id}/cancel",
    response_model=SettlementBatchResponse,
)
async def cancel_settlement(
    tenant_id: uuid.UUID,
    batch_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Cancel a pending settlement batch (debtor or admin).

    Withdraws the settlement request. The underlying transfers keep
    their status — the money is still owed, only the request to settle
    it is gone.
    """
    service = _settlement_service(db)
    try:
        batch = await service.cancel_batch(
            batch_id=batch_id,
            tenant_id=tenant_id,
            actor_member_id=current_member.id,
        )
        return await _batch_response_with_names(service, tenant_id, batch)
    except ValueError as e:
        detail = str(e)
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in detail.lower()
            else status.HTTP_403_FORBIDDEN
            if "access denied" in detail.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)


# --- Helpers ---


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
    if not is_staff(current_member.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can access tenant-wide settlements",
        )


def _resolve_pairs_target_member_id(
    current_member: TenantMember,
    member_id: uuid.UUID | None,
) -> uuid.UUID:
    """Resolve whose debt pairs to read; admins may read another member's."""
    if member_id and member_id != current_member.id:
        if not is_staff(current_member.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can view another member's debts",
            )
        return member_id
    return current_member.id


def _credit_pairs_to_debt_pair_responses(
    credit_raw: list[dict],
) -> list[DebtPairResponse]:
    """Flip credit pairs to the DebtPairResponse counterparty convention.

    The credit pair's counterparty is ``from_member_id`` in raw form; flip to
    the DebtPairResponse convention where the counterparty lives in
    to_member_id so the frontend can render both sides uniformly.
    """
    return [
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


def _batch_to_response(batch: SettlementBatch) -> SettlementBatchResponse:
    remaining = _batch_remaining_amount(batch)
    return SettlementBatchResponse(
        id=batch.id,
        tenant_id=batch.tenant_id,
        from_member_id=batch.from_member_id,
        to_member_id=batch.to_member_id,
        total_amount=batch.total_amount,
        transfer_count=batch.transfer_count,
        status=batch.status,
        bank_config_id=batch.bank_config_id,
        paid_at=_batch_paid_at(batch),
        created_by=batch.created_by,
        transfer_ids=_batch_transfer_ids(batch),
        paid_amount=batch.paid_amount,
        remaining_amount=remaining,
        created_at=getattr(batch, "created_at", None),
    )


async def _batch_response_with_names(
    service: SettlementService, tenant_id: uuid.UUID, batch: SettlementBatch
) -> SettlementBatchResponse:
    """Batch response enriched with both member names."""
    response = _batch_to_response(batch)
    triple = await service.get_batch_with_members(batch.id, tenant_id)
    if triple is not None:
        _, from_member, to_member = triple
        response.from_member_name = from_member.name if from_member else ""
        response.to_member_name = to_member.name if to_member else ""
    return response


def _batch_paid_at(batch: SettlementBatch) -> str | None:
    """String form of the batch paid-at timestamp, if set."""
    if batch.paid_at:
        return str(batch.paid_at)
    return None


def _batch_transfer_ids(batch: SettlementBatch) -> list[uuid.UUID]:
    """IDs of the transfers attached to the batch."""
    if not batch.transfers:
        return []
    return [t.id for t in batch.transfers]


def _batch_remaining_amount(batch: SettlementBatch) -> int:
    """Sum of the remaining amounts of still-outstanding transfers."""
    if not batch.transfers:
        return 0
    return sum(
        t.remaining_amount
        for t in batch.transfers
        if t.status in ("pending", "progressing", "partially_paid")
    )
