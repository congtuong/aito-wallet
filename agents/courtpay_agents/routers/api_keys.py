"""API keys router for BYOK (Bring Your Own Key) management."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.auth import get_current_user
from courtpay_agents.crypto import encrypt_key
from courtpay_agents.database import get_db
from courtpay_agents.models.user_api_key import UserApiKey

router = APIRouter(prefix="/keys", tags=["api-keys"])


class StoreKeyRequest(BaseModel):
    """Request model for storing API key."""

    provider: str  # "gemini", "openai", "anthropic", "openrouter"
    api_key: str


class KeyResponse(BaseModel):
    """Response model for API key."""

    provider: str
    masked_key: str


@router.post("", response_model=KeyResponse, status_code=status.HTTP_201_CREATED)
async def store_api_key(
    request: StoreKeyRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """Store encrypted API key for a user.

    Args:
        request: Store key request
        db: Database session
        user: Authenticated user from JWT

    Returns:
        Masked key confirmation
    """
    # Validate provider
    valid_providers = ["gemini", "openai", "anthropic", "openrouter"]
    if request.provider not in valid_providers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid provider. Must be one of: {valid_providers}",
        )

    # Get user_id from JWT
    user_id = user["user_id"]

    # Check if key already exists for this user/provider
    stmt = select(UserApiKey).where(
        UserApiKey.user_id == user_id,
        UserApiKey.provider == request.provider,
    )
    result = await db.execute(stmt)
    existing_key = result.scalar_one_or_none()

    # Encrypt and store key
    encrypted = encrypt_key(request.api_key)

    if existing_key:
        # Update existing key
        existing_key.encrypted_key = encrypted
    else:
        # Create new key record
        key_record = UserApiKey(
            user_id=user_id,
            provider=request.provider,
            encrypted_key=encrypted,
        )
        db.add(key_record)

    await db.flush()

    # Return masked key
    masked = f"{request.api_key[:8]}...{request.api_key[-4:]}" if len(request.api_key) > 12 else "****"

    return KeyResponse(provider=request.provider, masked_key=masked)


@router.get("", response_model=list[KeyResponse])
async def list_api_keys(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """List all API keys for a user (masked).

    Args:
        db: Database session
        user: Authenticated user from JWT

    Returns:
        List of masked keys
    """
    # Get user_id from JWT
    user_id = user["user_id"]

    stmt = select(UserApiKey).where(UserApiKey.user_id == user_id)
    result = await db.execute(stmt)
    keys = result.scalars().all()

    # Return masked keys
    return [
        KeyResponse(
            provider=key.provider,
            masked_key="****...****",  # Don't reveal any part of stored key
        )
        for key in keys
    ]


@router.delete("/{provider}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    provider: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """Delete API key for a user and provider.

    Args:
        provider: Provider name
        db: Database session
        user: Authenticated user from JWT
    """
    # Get user_id from JWT
    user_id = user["user_id"]

    stmt = select(UserApiKey).where(
        UserApiKey.user_id == user_id,
        UserApiKey.provider == provider,
    )
    result = await db.execute(stmt)
    key = result.scalar_one_or_none()

    if key:
        await db.delete(key)
        await db.flush()
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No key found for provider: {provider}",
        )
