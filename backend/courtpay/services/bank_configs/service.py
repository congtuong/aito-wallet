"""BankConfig CRUD service.

Reads/writes go through ``SQLAlchemyRepository``; the router maps
``ValueError`` (invalid bin / conflict) and ``LookupError`` (not found)
to HTTP responses.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.bank_config import BankConfig
from courtpay.services.payments.bankqr import BANK_LIST
from courtpay.shared.repository import SQLAlchemyRepository


class BankConfigService:
    """CRUD over BankConfig rows scoped by tenant."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = SQLAlchemyRepository(BankConfig, session)

    async def list_for_tenant(self, tenant_id: uuid.UUID) -> list[BankConfig]:
        stmt = select(BankConfig).where(BankConfig.tenant_id == tenant_id)
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_for_tenant(
        self, tenant_id: uuid.UUID, bank_config_id: uuid.UUID
    ) -> BankConfig:
        stmt = select(BankConfig).where(
            BankConfig.id == bank_config_id,
            BankConfig.tenant_id == tenant_id,
        )
        config = (await self.session.execute(stmt)).scalar_one_or_none()
        if config is None:
            raise LookupError(f"bank config {bank_config_id} not found")
        return config

    async def create(
        self,
        *,
        tenant_id: uuid.UUID,
        bank_bin: str,
        bank_account_number: str,
        bank_account_name: str,
        label: str | None,
        is_default: bool,
    ) -> BankConfig:
        bank_name, bank_short_name = self._resolve_bank_info(bank_bin)
        if is_default:
            await self._clear_defaults(tenant_id)
        config = BankConfig(
            tenant_id=tenant_id,
            bank_bin=bank_bin,
            bank_name=bank_name,
            bank_short_name=bank_short_name,
            bank_account_number=bank_account_number,
            bank_account_name=bank_account_name,
            label=label,
            is_default=is_default,
        )
        self.session.add(config)
        await self.session.flush()
        await self.session.refresh(config)
        return config

    async def update(
        self,
        *,
        tenant_id: uuid.UUID,
        bank_config_id: uuid.UUID,
        changes: dict,
    ) -> BankConfig:
        config = await self.get_for_tenant(tenant_id, bank_config_id)
        self._apply_bank_bin(config, changes)
        if changes.get("is_default") is True:
            await self._clear_defaults(tenant_id, exclude_id=bank_config_id)
        self._apply_field_changes(config, changes)
        if "is_default" in changes:
            config.is_default = changes["is_default"]
        await self.session.flush()
        await self.session.refresh(config)
        return config

    @classmethod
    def _apply_bank_bin(cls, config: BankConfig, changes: dict) -> None:
        """Sync the resolved bank name/short name when the bin changes."""
        if "bank_bin" not in changes:
            return
        bank_name, bank_short_name = cls._resolve_bank_info(changes["bank_bin"])
        config.bank_name = bank_name
        config.bank_short_name = bank_short_name

    @staticmethod
    def _apply_field_changes(config: BankConfig, changes: dict) -> None:
        """Copy plain field changes onto the config row."""
        for field, value in changes.items():
            if field == "bank_bin":
                config.bank_bin = value
            elif field != "is_default":
                setattr(config, field, value)

    async def delete(self, tenant_id: uuid.UUID, bank_config_id: uuid.UUID) -> None:
        config = await self.get_for_tenant(tenant_id, bank_config_id)
        await self.session.delete(config)
        await self.session.flush()

    @staticmethod
    def _resolve_bank_info(bin_code: str) -> tuple[str, str]:
        for bank in BANK_LIST:
            if bank["bin"] == bin_code:
                return bank["name"], bank["shortName"]
        raise ValueError(f"Invalid bank bin code: {bin_code}")

    async def _clear_defaults(
        self, tenant_id: uuid.UUID, exclude_id: uuid.UUID | None = None
    ) -> None:
        stmt = select(BankConfig).where(
            BankConfig.tenant_id == tenant_id,
            BankConfig.is_default.is_(True),
        )
        if exclude_id:
            stmt = stmt.where(BankConfig.id != exclude_id)
        for default in (await self.session.execute(stmt)).scalars().all():
            default.is_default = False
