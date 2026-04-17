"""Webhook router for payment provider notifications."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.database import get_db
from app.schemas.payment import PaymentResponse
from app.services.payments.protocols import PaymentParser
from app.services.payments.sepay import SePayParser
from app.services.payments.service import PaymentService
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])

# Provider parser mapping
PARSERS: dict[str, PaymentParser] = {
    "sepay": SePayParser(),
}


async def get_payment_service(
    provider: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentService:
    """Get PaymentService with appropriate parser injected.

    Args:
        provider: Payment provider name
        db: Database session

    Returns:
        PaymentService instance

    Raises:
        HTTPException: If provider is not supported
    """
    parser = PARSERS.get(provider)
    if not parser:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported payment provider: {provider}",
        )
    return PaymentService(db, parser)


@router.post("/{provider}/{tenant_id}")
async def receive_webhook(
    provider: str,
    tenant_id: uuid.UUID,
    payload: dict,
    service: Annotated[PaymentService, Depends(get_payment_service)],
    authorization: Annotated[str | None, Header()] = None,
):
    """Receive webhook from payment provider.

    Args:
        provider: Payment provider name (e.g., "sepay")
        tenant_id: Tenant ID
        payload: Webhook payload from provider
        service: PaymentService with appropriate parser
        authorization: Authorization header content

    Returns:
        JSON with success status
    """
    try:
        await service.process_webhook(tenant_id, provider, payload, auth_header=authorization)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    # SePay requires {"success": true} response
    return {"success": True}
