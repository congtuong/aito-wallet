"""Payment router for manual payment management."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.pagination import PaginatedResponse, PaginationParams
from courtpay.schemas.payment import (
    BankTransferQRRequest,
    BankTransferQRResponse,
    PaymentCreate,
    PaymentResponse,
    PaymentVerify,
)
from courtpay.services.payments.bankqr import transfer_content as _transfer_content
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.payments.service import PaymentService
from courtpay.shared.dependencies import get_admin_member, get_tenant_member
from courtpay.shared.query import split_statuses as _split_statuses
from courtpay.shared.roles import is_staff
from courtpay.tasks.queue import ArqQueue

router = APIRouter(prefix="/api/tenants/{tenant_id}/payments", tags=["payments"])


async def get_payment_service(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> PaymentService:
    from courtpay.services.cache.service import RedisCacheService

    return PaymentService(
        db, SePayParser(), cache=RedisCacheService(), queue=ArqQueue()
    )


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment(
    tenant_id: uuid.UUID,
    payment_data: PaymentCreate,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    try:
        transfer = await service.record_manual(
            tenant_id,
            payment_data.member_id,
            payment_data.amount,
            payment_data.description,
            created_by=admin.id,
            idempotency_key=idempotency_key,
        )
    except ValueError as e:
        # The member is not a live member of this tenant, the amount is
        # unusable, or a settlement refused the payment — all caller errors.
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return PaymentResponse.model_validate(transfer)


@router.get("", response_model=PaginatedResponse[PaymentResponse])
async def list_payments(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    params: Annotated[PaginationParams, Depends()],
    source: str | None = None,
    status: str | None = None,
    exclude_status: str | None = None,
    member_id: uuid.UUID | None = None,
):
    # A member's deposits are theirs: non-admins are scoped to their own row,
    # whatever ``member_id`` they pass. Admins may filter on any member.
    is_admin = is_staff(current_member.role)
    scoped_member_id = member_id if is_admin else current_member.id
    payments, total = await service.list_payments(
        tenant_id,
        page=params.page,
        page_size=params.page_size,
        source=source,
        status=status,
        # Hiding cancelled/rejected rows in the client left the page count
        # describing rows the user cannot see, so the pager walked into empty
        # pages. Excluding them in the query keeps `total` exact.
        exclude_status=_split_statuses(exclude_status),
        member_id=scoped_member_id,
    )
    return PaginatedResponse.create(
        items=[PaymentResponse.model_validate(p) for p in payments],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.patch("/{payment_id}", response_model=PaymentResponse)
async def update_payment_status(
    tenant_id: uuid.UUID,
    payment_id: uuid.UUID,
    status_data: PaymentVerify,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    try:
        if status_data.status == "verified":
            transfer = await service.verify(tenant_id, payment_id, admin.id)
        elif status_data.status == "rejected":
            transfer = await service.reject(tenant_id, payment_id, admin.id)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_data.status}",
            )
        return PaymentResponse.model_validate(transfer)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/bank-transfer-requests",
    response_model=BankTransferQRResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_bank_transfer_qr(
    tenant_id: uuid.UUID,
    request_data: BankTransferQRRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    """Generate Bank QR for a pending bank transfer. Stateless - no DB record."""
    try:
        transfer, bank_details, qr_payload = await service.generate_bank_qr(
            tenant_id,
            current_member.id,
            request_data.transfer_id,
            request_data.bank_config_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    from courtpay.services.payments.bank_list import bank_short_name_for_bin

    payer = (
        await service.member_repo.get_by_id(transfer.from_member_id)
        if transfer.from_member_id
        else None
    )
    receiver = await service.member_repo.get_by_id(transfer.to_member_id)
    return BankTransferQRResponse(
        transfer_id=transfer.id,
        tenant_id=transfer.tenant_id,
        payer_member_id=transfer.from_member_id,
        receiver_member_id=transfer.to_member_id,
        amount=transfer.amount,
        paid_amount=transfer.paid_amount,
        remaining_amount=transfer.remaining_amount,
        description=transfer.description,
        transfer_content=_transfer_content(transfer.id),
        status=transfer.status,
        bank_bin=bank_details["bank_bin"],
        bank_account_number=bank_details["bank_account_number"],
        bank_account_name=bank_details["bank_account_name"],
        bank_name=bank_short_name_for_bin(bank_details["bank_bin"]),
        from_member_name=payer.name if payer else None,
        to_member_name=receiver.name if receiver else None,
        bank_code=bank_details.get("bank_code"),
        momo_link=bank_details.get("momo_link"),
        qr_payload=qr_payload,
        created_at=transfer.created_at,
    )


@router.post("/{payment_id}/request-review", response_model=PaymentResponse)
async def request_payment_review(
    tenant_id: uuid.UUID,
    payment_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    """Payer requests receiver to review the payment."""
    try:
        transfer = await service.request_review(
            tenant_id, payment_id, current_member.id
        )
        return PaymentResponse.model_validate(transfer)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{payment_id}/approve", response_model=PaymentResponse)
async def approve_payment_review(
    tenant_id: uuid.UUID,
    payment_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    notification_id: uuid.UUID | None = None,
):
    """Receiver approves the payment review."""
    try:
        transfer = await service.approve_payment(
            tenant_id, payment_id, current_member.id, notification_id=notification_id
        )
        return PaymentResponse.model_validate(transfer)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{payment_id}/reject", response_model=PaymentResponse)
async def reject_payment_review(
    tenant_id: uuid.UUID,
    payment_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
    notification_id: uuid.UUID | None = None,
):
    """Receiver rejects the payment review."""
    try:
        transfer = await service.reject_payment(
            tenant_id, payment_id, current_member.id, notification_id=notification_id
        )
        return PaymentResponse.model_validate(transfer)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
