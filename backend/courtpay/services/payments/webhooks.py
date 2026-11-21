"""Webhook router for payment provider notifications.

The body format here is the provider's, not ours: SePay counts a delivery as
delivered only for HTTP 200/201 with the body exactly ``{"success": true}``,
so this router is excluded from the REST envelope (see
``courtpay.shared.envelope``). SePay also lets the merchant pick the
content type, so JSON, ``application/x-www-form-urlencoded`` and
``multipart/form-data`` all parse to the same dict.
"""

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.services.payments.protocols import PaymentParser
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.payments.service import PaymentService

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])

# Provider parser mapping
PARSERS: dict[str, PaymentParser] = {
    "sepay": SePayParser(),
}

# SePay documents exactly this body as the acknowledgement.
ACK_BODY: dict[str, bool] = {"success": True}


async def get_payment_service(
    provider: str,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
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


async def _read_payload(request: Request) -> dict[str, Any]:
    """Parse the body as JSON, urlencoded form or multipart form."""
    content_type = (
        (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    )

    if (
        content_type == "multipart/form-data"
        or content_type == "application/x-www-form-urlencoded"
    ):
        form = await request.form()
        return {key: value for key, value in form.items() if isinstance(value, str)}

    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON payload",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload must be a JSON object",
        )
    return payload


@router.post("/{provider}/{user_id}")
async def receive_webhook(
    provider: str,
    user_id: uuid.UUID,
    request: Request,
    service: Annotated[PaymentService, Depends(get_payment_service)],
    authorization: Annotated[str | None, Header()] = None,
):
    """Receive webhook from payment provider."""
    payload = await _read_payload(request)

    try:
        await service.process_webhook(
            user_id, provider, payload, auth_header=authorization
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # SePay requires exactly {"success": true} — nothing else counts.
    return ACK_BODY
