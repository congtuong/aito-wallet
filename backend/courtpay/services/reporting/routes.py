"""Reports API endpoints.

This module provides endpoints for generating tenant reports including
summary, monthly breakdown, debt reports, and CSV exports.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.schemas.report import (
    ReportSummary,
    DebtEntry,
    MonthlyBreakdown,
    ExportResponse,
)
from courtpay.services.reporting.service import ReportingService
from courtpay.services.reporting.export import export_to_csv
from courtpay.shared.dependencies import get_tenant_member, get_admin_member
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.pagination import PaginatedData, PaginationParams

router = APIRouter(prefix="/api/tenants/{tenant_id}/reports", tags=["reports"])


@router.get("/summary", response_model=ReportSummary)
async def get_summary(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Generate summary report with totals by category.

    Returns aggregate statistics including:
    - Total payments (verified only)
    - Total cash outs (closed only)
    - Total transfers
    - Category breakdown for cash outs
    """
    service = ReportingService(db)
    summary = await service.summary(tenant_id)
    return summary


@router.get("/monthly", response_model=list[MonthlyBreakdown])
async def get_monthly_breakdown(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Generate monthly breakdown of transactions.

    Returns a list of monthly breakdowns sorted by month, including:
    - Total payments per month
    - Total cash outs per month
    - Total transfers per month
    """
    service = ReportingService(db)
    monthly = await service.monthly_breakdown(tenant_id)
    return monthly


@router.get("/debts", response_model=PaginatedData[DebtEntry])
async def get_debts(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    params: PaginationParams = Depends(),
):
    """Generate debt report showing who owes whom with simplification."""
    service = ReportingService(db)
    items, total = await service.debts(
        tenant_id=tenant_id, page=params.page, page_size=params.page_size
    )
    return PaginatedData(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/export", response_model=ExportResponse)
async def export_data(
    tenant_id: uuid.UUID,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    format: str = Query(
        "csv", description="Export format (currently only csv supported)"
    ),
):
    """Export tenant data in specified format.

    Supported formats:
    - csv: Comma-separated values with all transactions

    Returns the export data with content type information.
    """
    if format.lower() != "csv":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format: {format}. Currently only 'csv' is supported.",
        )

    csv_data = await export_to_csv(db, tenant_id, format)

    return ExportResponse(
        data=csv_data,
        format="csv",
        content_type="text/csv",
    )
