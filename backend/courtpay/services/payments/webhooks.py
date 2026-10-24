"""Webhook router for payment provider notifications."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from courtpay.database import get_db
from courtpay.services.payments.protocols import PaymentParser
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.payments.service import PaymentService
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
    from courtpay.services.cache.service import RedisCacheService

    return PaymentService(db, parser, cache=RedisCacheService())


@router.post("/{provider}/{user_id}")
async def receive_webhook(
    provider: str,
    user_id: uuid.UUID,
    payload: dict,
    service: Annotated[PaymentService, Depends(get_payment_service)],
    authorization: Annotated[str | None, Header()] = None,
):
    """Receive webhook from payment provider.

    Args:
        provider: Payment provider name (e.g., "sepay")
        user_id: User ID whose webhook secret to validate against
        payload: Webhook payload from provider
        service: PaymentService with appropriate parser
        authorization: Authorization header content

    Returns:
        JSON with success status
    """
    try:
        await service.process_webhook(
            user_id, provider, payload, auth_header=authorization
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # SePay requires {"success": true} response
    return {"success": True}
