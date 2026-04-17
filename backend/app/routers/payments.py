"""Payment router for manual payment management."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_db
from app.schemas.payment import (
    BankTransferRequestCreate,
    BankTransferRequestResponse,
    PaymentCreate,
    PaymentResponse,
    PaymentVerify,
)
from app.models.tenant_member import TenantMember
from app.services.payments.sepay import SePayParser
from app.services.payments.service import PaymentService
from app.shared.dependencies import get_tenant_member
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/tenants/{tenant_id}/payments", tags=["payments"])


async def get_payment_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentService:
    """Get PaymentService instance.

    Args:
        db: Database session

    Returns:
        PaymentService instance with default parser
    """
    return PaymentService(db, SePayParser())


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment(
    tenant_id: uuid.UUID,
    payment_data: PaymentCreate,
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    """Record a manual payment (requires verification).

    Args:
        tenant_id: Tenant ID
        payment_data: Payment creation data
        service: PaymentService instance

    Returns:
        Created Payment in pending status
    """
    payment = await service.record_manual(
        tenant_id,
        payment_data.member_id,
        payment_data.amount,
        payment_data.description,
    )
    return PaymentResponse.model_validate(payment)


@router.get("", response_model=list[PaymentResponse])
async def list_payments(
    tenant_id: uuid.UUID,
    service: Annotated[PaymentService, Depends(get_payment_service)],
    source: str | None = None,
    status: str | None = None,
    member_id: uuid.UUID | None = None,
):
    """List payments with optional filtering.

    Args:
        tenant_id: Tenant ID
        service: PaymentService instance
        source: Optional filter by payment source
        member_id: Optional filter by member

    Returns:
        List of Payments
    """
    payments = await service.list_payments(
        tenant_id,
        source=source,
        status=status,
        member_id=member_id,
    )
    return [PaymentResponse.model_validate(p) for p in payments]


@router.patch("/{payment_id}", response_model=PaymentResponse)
async def update_payment_status(
    tenant_id: uuid.UUID,
    payment_id: uuid.UUID,
    status_data: PaymentVerify,
    verifier_id: uuid.UUID,
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    """Verify or reject a pending payment.

    Args:
        tenant_id: Tenant ID (for consistency, not used directly)
        payment_id: Payment ID to update
        status_data: Status update data
        verifier_id: ID of member verifying/rejecting the payment
        service: PaymentService instance

    Returns:
        Updated Payment

    Raises:
        HTTPException: If payment not found or invalid status transition
    """
    try:
        if status_data.status == "verified":
            payment = await service.verify(payment_id, verifier_id)
        elif status_data.status == "rejected":
            payment = await service.reject(payment_id, verifier_id)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_data.status}",
            )
        return PaymentResponse.model_validate(payment)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/bank-transfer-requests",
    response_model=BankTransferRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_bank_transfer_request(
    tenant_id: uuid.UUID,
    request_data: BankTransferRequestCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
):
    try:
        transfer_request, receiver_user, qr_payload = (
            await service.create_bank_transfer_request(
                tenant_id,
                current_member.id,
                request_data.receiver_member_id,
                request_data.amount,
                request_data.description,
            )
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return BankTransferRequestResponse(
        id=transfer_request.id,
        tenant_id=transfer_request.tenant_id,
        payer_member_id=transfer_request.payer_member_id,
        receiver_member_id=transfer_request.receiver_member_id,
        amount=transfer_request.amount,
        description=transfer_request.description,
        transfer_content=transfer_request.transfer_content,
        status=transfer_request.status,
        bank_bin=receiver_user.bank_bin,
        bank_account_number=receiver_user.bank_account_number,
        bank_account_name=receiver_user.bank_account_name,
        qr_payload=qr_payload,
        created_at=transfer_request.created_at,
    )
