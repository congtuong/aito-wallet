import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.recurring import (
    CashOutFromRecurringResponse,
    RecurringCashOutCreate,
    RecurringCashOutResponse,
    RecurringCashOutUpdate,
)
from app.services.recurring.service import RecurringService
from app.schemas.pagination import PaginatedData, PaginationParams

router = APIRouter(prefix="/api/recurring", tags=["recurring"])


@router.post(
    "", response_model=RecurringCashOutResponse, status_code=status.HTTP_201_CREATED
)
async def create_recurring(
    tenant_id: uuid.UUID,
    data: RecurringCashOutCreate,
    created_by: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Create a new recurring cash out."""
    service = RecurringService(session)
    try:
        recurring = await service.create(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=data.paid_by,
            title=data.title,
            category=data.category,
            line_items=[item.model_dump() for item in data.line_items],
            cron_pattern=data.cron_pattern,
        )
        return _to_response(recurring)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=PaginatedData[RecurringCashOutResponse])
async def list_recurring(
    tenant_id: uuid.UUID,
    category: str | None = None,
    is_active: bool | None = None,
    params: PaginationParams = Depends(),
    session: AsyncSession = Depends(get_db),
):
    """List recurring cash outs for a tenant with optional filters."""
    service = RecurringService(session)
    items, total = await service.list(
        tenant_id=tenant_id,
        category=category,
        is_active=is_active,
        page=params.page,
        page_size=params.page_size,
    )
    return PaginatedData(
        items=[_to_response(r) for r in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/{recurring_id}", response_model=RecurringCashOutResponse)
async def get_recurring(
    recurring_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Get a recurring cash out by ID."""
    service = RecurringService(session)
    recurring = await service.get(recurring_id)
    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recurring cash out not found"
        )
    return _to_response(recurring)


@router.patch("/{recurring_id}", response_model=RecurringCashOutResponse)
async def update_recurring(
    recurring_id: uuid.UUID,
    data: RecurringCashOutUpdate,
    session: AsyncSession = Depends(get_db),
):
    """Update a recurring cash out."""
    service = RecurringService(session)
    try:
        recurring = await service.update(
            recurring_id, **data.model_dump(exclude_unset=True)
        )
        return _to_response(recurring)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{recurring_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recurring(
    recurring_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Delete a recurring cash out."""
    service = RecurringService(session)
    result = await service.delete(recurring_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recurring cash out not found"
        )


@router.post("/{recurring_id}/toggle", response_model=RecurringCashOutResponse)
async def toggle_recurring(
    recurring_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Toggle pause/resume on a recurring cash out."""
    service = RecurringService(session)
    try:
        recurring = await service.toggle(recurring_id)
        return _to_response(recurring)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{recurring_id}/execute", response_model=CashOutFromRecurringResponse)
async def execute_recurring(
    recurring_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Execute a recurring cash out to create a cash out."""
    service = RecurringService(session)
    try:
        cash_out = await service.execute(recurring_id)
        recurring = await service.get(recurring_id)
        return CashOutFromRecurringResponse(
            cash_out_id=cash_out.id,
            recurring_id=recurring_id,
            next_run=recurring.next_run,
        )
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
        line_items=[
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "amount": item["quantity"] * item["unit_price"],
                "split_type": item.get("split_type", "equal"),
                "participant_ids": [uuid.UUID(pid) for pid in item["participant_ids"]],
                "custom_amounts": item.get("custom_amounts"),
                "percentages": item.get("percentages"),
            }
            for item in line_items
        ],
        cron_pattern=recurring.cron_pattern,
        next_run=recurring.next_run,
        is_active=recurring.is_active,
        created_at=recurring.created_at,
    )
