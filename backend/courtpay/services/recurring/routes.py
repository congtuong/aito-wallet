import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.schemas.recurring import (
    CashOutFromRecurringResponse,
    RecurringCashOutCreate,
    RecurringCashOutResponse,
    RecurringCashOutUpdate,
)
from courtpay.services.recurring.service import (
    RecurringPermissionDenied,
    RecurringService,
)
from courtpay.shared.money import line_subtotal, parse_quantity
from courtpay.schemas.pagination import PaginatedData, PaginationParams
from courtpay.shared.dependencies import get_tenant_member
from courtpay.models.tenant_member import TenantMember
from typing import Annotated

router = APIRouter(prefix="/api/tenants/{tenant_id}/recurring", tags=["recurring"])


def _legacy_amount(item: dict) -> int:
    """Rows written before ``amount`` was stored fall back to the subtotal."""
    if "amount" in item:
        return item["amount"]
    return line_subtotal(
        parse_quantity(item["quantity"]), item["unit_price"]
    ) - item.get("discount_amount", 0)


@router.post(
    "", response_model=RecurringCashOutResponse, status_code=status.HTTP_201_CREATED
)
async def create_recurring(
    tenant_id: uuid.UUID,
    data: RecurringCashOutCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Create a new recurring cash out as the authenticated member."""
    if str(current_member.tenant_id) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Tenant mismatch"
        )

    service = RecurringService(session)
    try:
        recurring = await service.create(
            tenant_id=tenant_id,
            created_by=current_member.id,
            paid_by=data.paid_by,
            title=data.title,
            category=data.category,
            line_items=[item.model_dump() for item in data.line_items],
            cron_pattern=data.cron_pattern,
            discount_amount=data.discount_amount,
        )
        return _to_response(recurring)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=PaginatedData[RecurringCashOutResponse])
async def list_recurring(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    category: str | None = None,
    is_active: bool | None = None,
    title_search: str | None = None,
    params: PaginationParams = Depends(),
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """List recurring cash outs for a tenant with optional filters."""
    service = RecurringService(session)
    items, total = await service.list(
        tenant_id=tenant_id,
        category=category,
        is_active=is_active,
        title_search=title_search,
        page=params.page,
        page_size=params.page_size,
    )
    return PaginatedData.create(
        items=[_to_response(r) for r in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/{recurring_id}", response_model=RecurringCashOutResponse)
async def get_recurring(
    tenant_id: uuid.UUID,
    recurring_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Get a recurring cash out by ID."""
    service = RecurringService(session)
    recurring = await service.get(tenant_id, recurring_id)
    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recurring cash out not found"
        )
    return _to_response(recurring)


@router.patch("/{recurring_id}", response_model=RecurringCashOutResponse)
async def update_recurring(
    tenant_id: uuid.UUID,
    recurring_id: uuid.UUID,
    data: RecurringCashOutUpdate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Update a recurring cash out (creator or admin/owner)."""
    service = RecurringService(session)
    try:
        # First ensure it exists in this tenant
        existing = await service.get(tenant_id, recurring_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recurring cash out not found",
            )

        recurring = await service.update(
            tenant_id,
            recurring_id,
            current_member.id,
            **data.model_dump(exclude_unset=True),
        )
        return _to_response(recurring)
    except RecurringPermissionDenied as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{recurring_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recurring(
    tenant_id: uuid.UUID,
    recurring_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Delete a recurring cash out (creator or admin/owner)."""
    service = RecurringService(session)
    # Check if exists in tenant first
    existing = await service.get(tenant_id, recurring_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recurring cash out not found"
        )

    try:
        result = await service.delete(tenant_id, recurring_id, current_member.id)
    except RecurringPermissionDenied as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recurring cash out not found"
        )


@router.post("/{recurring_id}/toggle", response_model=RecurringCashOutResponse)
async def toggle_recurring(
    tenant_id: uuid.UUID,
    recurring_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Toggle pause/resume on a recurring cash out (creator or admin/owner)."""
    service = RecurringService(session)
    try:
        # Check if exists in tenant first
        existing = await service.get(tenant_id, recurring_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recurring cash out not found",
            )

        recurring = await service.toggle(tenant_id, recurring_id, current_member.id)
        return _to_response(recurring)
    except RecurringPermissionDenied as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{recurring_id}/execute", response_model=CashOutFromRecurringResponse)
async def execute_recurring(
    tenant_id: uuid.UUID,
    recurring_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Execute a recurring cash out (creator or admin/owner)."""
    service = RecurringService(session)
    try:
        # Check if exists in tenant first
        existing = await service.get(tenant_id, recurring_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recurring cash out not found",
            )

        cash_out = await service.execute(tenant_id, recurring_id, current_member.id)
        recurring = await service.get(tenant_id, recurring_id)
        return CashOutFromRecurringResponse(
            cash_out_id=cash_out.id,
            recurring_id=recurring_id,
            next_run=recurring.next_run,
        )
    except RecurringPermissionDenied as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


def _to_response(recurring) -> RecurringCashOutResponse:
    """Convert RecurringCashOut model to response schema."""
    import json

    line_items = json.loads(recurring.line_items)
    return RecurringCashOutResponse(
        id=recurring.id,
        tenant_id=recurring.tenant_id,
        created_by=recurring.created_by,
        paid_by=recurring.paid_by,
        title=recurring.title,
        category=recurring.category,
        total_amount=recurring.total_amount,
        discount_amount=recurring.discount_amount,
        line_items=[
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "discount_amount": item.get("discount_amount", 0),
                "amount": _legacy_amount(item),
                "split_type": item.get("split_type", "equal"),
                "participant_ids": [
                    uuid.UUID(pid) for pid in item.get("participant_ids", [])
                ],
                "participant_names": item.get("participant_names"),
                "custom_amounts": item.get("custom_amounts"),
                "percentages": item.get("percentages"),
                "participant_slots": item.get("participant_slots"),
            }
            for item in line_items
        ],
        cron_pattern=recurring.cron_pattern,
        next_run=recurring.next_run,
        is_active=recurring.is_active,
        created_at=recurring.created_at,
    )
