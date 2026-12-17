import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.cash_out import CashOut
from courtpay.models.event import Event
from courtpay.schemas.cash_out import (
    CashOutCreate,
    CashOutMemberShareResponse,
    CashOutResponse,
    CashOutTransferOwnership,
    CashOutUpdate,
    CashOutValidateRequest,
    CashOutValidateResponse,
)
from courtpay.services.cash_outs.service import CashOutService
from courtpay.shared.roles import is_staff
from courtpay.shared.dependencies import get_tenant_member
from courtpay.shared.throttles import CREATE_CASH_OUT
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse
from courtpay.tasks.queue import ArqQueue
from typing import Annotated

router = APIRouter(prefix="/api/tenants/{tenant_id}/cash-outs", tags=["cash-outs"])


def _service(session: AsyncSession, *, with_queue: bool = False) -> CashOutService:
    """Build the service with a cache so mutations invalidate debt summaries.

    Closing an expense creates the debts the tenant's summary shows; without
    this the summary served a cached "no debts" answer for up to ten minutes.
    """
    from courtpay.services.cache.service import RedisCacheService

    return CashOutService(
        session,
        queue=ArqQueue() if with_queue else None,
        cache=RedisCacheService(),
    )


@router.post("", response_model=CashOutResponse, status_code=status.HTTP_201_CREATED)
async def create_cash_out(
    tenant_id: uuid.UUID,
    data: CashOutCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Create a new cash out."""
    CREATE_CASH_OUT.enforce(current_member.id)
    service = _service(session, with_queue=True)
    try:
        cash_out = await service.create(
            tenant_id=tenant_id,
            created_by=current_member.id,
            paid_by=data.paid_by,
            title=data.title,
            category=data.category,
            line_items_data=[item.model_dump() for item in data.line_items],
            notes=data.notes,
            discount_amount=data.discount_amount,
            total_amount=data.total_amount,
        )
        return CashOutResponse.model_validate(cash_out)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=PaginatedResponse[CashOutResponse])
async def list_cash_outs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    status: str | None = None,
    exclude_status: str | None = None,
    category: str | None = None,
    paid_by: uuid.UUID | None = None,
    title_search: str | None = None,
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """List cash outs with optional filters.

    Admin/owner/tenant_admin see the whole tenant. Everyone else sees only
    expenses they created, paid for, or participate in.
    """
    from courtpay.shared.query import split_statuses

    service = _service(session)
    staff_view = is_staff(current_member.role)
    items, total = await service.list(
        tenant_id=tenant_id,
        status=status,
        exclude_status=split_statuses(exclude_status),
        category=category,
        paid_by=paid_by,
        title_search=title_search,
        member_id=None if staff_view else current_member.id,
        page=params.page,
        page_size=params.page_size,
    )
    return PaginatedResponse.create(
        items=[CashOutResponse.model_validate(co) for co in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/validate", response_model=CashOutValidateResponse)
async def validate_cash_out(
    tenant_id: uuid.UUID,
    data: CashOutValidateRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Dry-run a cash-out draft: split arithmetic and totals, no writes.

    Returns every problem found instead of failing on the first one, so
    a caller can correct the draft in a single pass.
    """
    service = _service(session)
    result = await service.validate(
        tenant_id=tenant_id,
        paid_by=data.paid_by,
        line_items_data=[item.model_dump() for item in data.line_items],
        discount_amount=data.discount_amount,
        total_amount=data.total_amount,
    )
    return CashOutValidateResponse(**result)


@router.post("/{cash_out_id}/reopen", response_model=CashOutResponse)
async def reopen_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Reopen a closed or cancelled cash out for editing.

    Withdraws the outstanding settlement transfers and recalculates the
    affected balances. Re-closing the cash out creates them again.
    """
    service = _service(session)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        reopened = await service.reopen(cash_out_id, current_member.id)
        return CashOutResponse.model_validate(reopened)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_reopen_error_status(detail),
            detail=detail,
        )


@router.get("/{cash_out_id}", response_model=CashOutResponse)
async def get_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Get a cash out by ID."""
    service = _service(session)
    cash_out = await service.get_with_participants(cash_out_id)
    await _ensure_cash_out_visible(cash_out, current_member, tenant_id, session)
    return CashOutResponse.model_validate(cash_out)


@router.post("/{cash_out_id}/notify", status_code=status.HTTP_204_NO_CONTENT)
async def resend_cash_out_notifications(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Re-queue the closed-invoice payment notifications (payer/creator only)."""
    service = _service(session, with_queue=True)
    cash_out = await service.get(cash_out_id)
    _ensure_cash_out_in_tenant(cash_out, tenant_id)
    try:
        await service.resend_closed_notifications(cash_out_id, current_member.id)
    except ValueError as e:
        raise HTTPException(status_code=_cash_out_error_status(str(e)), detail=str(e))


@router.patch("/{cash_out_id}", response_model=CashOutResponse)
async def update_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    data: CashOutUpdate,
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Update a cash out (only if open and member is authorized)."""
    service = _service(session)
    try:
        cash_out = await service.get_with_participants(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        await service.check_can_edit(cash_out, current_member.id)

        updated = await service.update(
            cash_out_id,
            actor_member_id=current_member.id,
            **_build_cash_out_update_kwargs(data),
        )
        return CashOutResponse.model_validate(updated)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.delete("/{cash_out_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Delete a cash out (only if open and member is authorized)."""
    service = _service(session)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        await service.check_can_edit(cash_out, current_member.id)

        await service.delete(cash_out_id, current_member.id)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.post("/{cash_out_id}/close", response_model=CashOutResponse)
async def close_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Close a cash out and update member balances."""
    service = _service(session, with_queue=True)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        await service.check_can_edit(cash_out, current_member.id)

        closed = await service.close(cash_out_id, current_member.id)
        return CashOutResponse.model_validate(closed)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.post("/{cash_out_id}/approve", response_model=CashOutResponse)
async def approve_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
    notification_id: uuid.UUID | None = None,
):
    """Approve a pending cash out as one of its participants."""
    service = _service(session, with_queue=True)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)
        updated = await service.cast_vote(
            cash_out_id,
            current_member.id,
            "approve",
            notification_id=notification_id,
        )
        return CashOutResponse.model_validate(updated)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.post("/{cash_out_id}/reject", response_model=CashOutResponse)
async def reject_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
    notification_id: uuid.UUID | None = None,
):
    """Reject a pending cash out as one of its participants."""
    service = _service(session, with_queue=True)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)
        updated = await service.cast_vote(
            cash_out_id,
            current_member.id,
            "reject",
            notification_id=notification_id,
        )
        return CashOutResponse.model_validate(updated)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.post("/{cash_out_id}/cancel", response_model=CashOutResponse)
async def cancel_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Cancel a closed cash out and reverse balance changes."""
    service = _service(session)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        await service.check_can_edit(cash_out, current_member.id)

        cancelled = await service.cancel(cash_out_id, current_member.id)
        return CashOutResponse.model_validate(cancelled)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.patch("/{cash_out_id}/transfer-ownership", response_model=CashOutResponse)
async def transfer_ownership(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    data: CashOutTransferOwnership,
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Transfer cash out ownership to another member."""
    service = _service(session)
    try:
        cash_out = await service.get(cash_out_id)
        _ensure_cash_out_in_tenant(cash_out, tenant_id)

        transferred = await service.transfer_ownership(
            cash_out_id, current_member.id, data.new_paid_by
        )
        return CashOutResponse.model_validate(transferred)
    except ValueError as e:
        detail = str(e)
        raise HTTPException(
            status_code=_cash_out_error_status(detail),
            detail=detail,
        )


@router.get(
    "/{cash_out_id}/participants", response_model=list[CashOutMemberShareResponse]
)
async def get_cash_out_participants(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Get derived member shares for a cash out."""
    service = _service(session)
    cash_out = await service.get_with_participants(cash_out_id)
    await _ensure_cash_out_visible(cash_out, current_member, tenant_id, session)
    return [
        CashOutMemberShareResponse(**share)
        for share in service.get_member_shares(cash_out)
    ]


# --- Helpers ---


def _ensure_cash_out_in_tenant(cash_out: CashOut | None, tenant_id: uuid.UUID) -> None:
    """Raise 404 when the cash out is missing or belongs to another tenant."""
    if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
        )


async def _ensure_cash_out_visible(
    cash_out: CashOut,
    member: TenantMember,
    tenant_id: uuid.UUID,
    session: AsyncSession,
) -> None:
    """Tenant + participant (or linked-event host) check for a single read."""
    _ensure_cash_out_in_tenant(cash_out, tenant_id)
    if CashOutService.can_view(cash_out, member):
        return
    host_stmt = select(Event.id).where(
        Event.cash_out_id == cash_out.id,
        Event.created_by_member_id == member.id,
    )
    if (await session.execute(host_stmt)).scalar_one_or_none() is not None:
        return
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
    )


def _build_cash_out_update_kwargs(data: CashOutUpdate) -> dict:
    """Build the update payload, renaming ``line_items`` for the service.

    ``exclude_unset`` belongs to the *update*: an omitted top-level field
    means "leave it alone". Nested line items are full replacements, so
    they keep their schema defaults (``quantity=1``, ``discount_amount=0``)
    — excluding those would hand the service a dict it cannot parse.
    """
    kwargs = data.model_dump(exclude_unset=True)
    if "line_items" in kwargs and kwargs["line_items"] is not None:
        kwargs["line_items_data"] = [
            item.model_dump() for item in (data.line_items or [])
        ]
        kwargs.pop("line_items")
    return kwargs


def _cash_out_error_status(detail: str) -> int:
    """Map a service error message to an HTTP status code."""
    lowered = detail.lower()
    if "not found" in lowered:
        return status.HTTP_404_NOT_FOUND
    if (
        "not authorized" in lowered
        or "access denied" in lowered
        or "only participants" in lowered
        or "member not found" in lowered
    ):
        return status.HTTP_403_FORBIDDEN
    if (
        "approval required" in lowered
        or "cannot close" in lowered
        or "cannot vote" in lowered
        or "cannot cancel" in lowered
        or "cannot delete" in lowered
        or "cannot edit" in lowered
        or "cannot reopen" in lowered
    ):
        return status.HTTP_409_CONFLICT
    return status.HTTP_400_BAD_REQUEST


def _cash_out_reopen_error_status(detail: str) -> int:
    """Map a reopen service error message to an HTTP status code."""
    lowered = detail.lower()
    if "not found" in lowered:
        return status.HTTP_404_NOT_FOUND
    if "access denied" in lowered:
        return status.HTTP_403_FORBIDDEN
    return status.HTTP_400_BAD_REQUEST
