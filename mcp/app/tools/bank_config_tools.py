"""MCP tools for bank configuration management."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.bank_config_repo import BankConfigRepo
from app.tools._response import ok


async def list_bank_configs(
    db: AsyncSession, tenant_id: str, bank_name: str | None = None
) -> dict:
    """List all bank account configurations for the group."""
    repo = BankConfigRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    configs = await repo.list_by_tenant(tenant_uuid, bank_name=bank_name)

    items = [
        {
            "id": str(cfg.id),
            "bank_name": cfg.bank_name,
            "bank_short_name": cfg.bank_short_name,
            "bank_bin": cfg.bank_bin,
            "bank_account_number": cfg.bank_account_number,
            "bank_account_name": cfg.bank_account_name,
            "is_default": cfg.is_default,
            "label": cfg.label,
        }
        for cfg in configs
    ]

    return ok(
        f"{len(items)} bank config(s) found",
        {"configs": items},
    )


async def get_bank_config(db: AsyncSession, tenant_id: str, config_id: str) -> dict:
    """Get details of a specific bank configuration."""
    repo = BankConfigRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    config_uuid = uuid.UUID(config_id)

    config = await repo.get_by_id_tenant(config_uuid, tenant_uuid)
    if not config:
        raise ValueError("Bank configuration not found or access denied.")

    return ok(
        f"Bank config: {config.bank_name} ({config.bank_account_number})",
        {
            "id": str(config.id),
            "bank_name": config.bank_name,
            "bank_short_name": config.bank_short_name,
            "bank_bin": config.bank_bin,
            "bank_account_number": config.bank_account_number,
            "bank_account_name": config.bank_account_name,
            "is_default": config.is_default,
            "label": config.label,
        },
    )
