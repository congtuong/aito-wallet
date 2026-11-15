"""Field-level checks on a cash-out draft.

The checks a cash-out draft must pass before it is written: the line items,
the split configuration and the reported shares.
"""

import uuid
from decimal import Decimal
from sqlalchemy import select
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.money import MAX_LINE_QUANTITY, assert_amount_within_limits


class CashOutValidationMixin:
    """Field-level checks on a cash-out draft."""

    def _validate_collect_line_items(
        self, line_items_data: list[dict], errors: list[str]
    ) -> tuple[list[dict], list[dict[str, int]]]:
        """Normalize every line item, collecting per-item errors."""
        prepared: list[dict] = []
        line_shares: list[dict[str, int]] = []

        for index, item in enumerate(line_items_data):
            try:
                processed = self._prepare_line_item(item, index)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            try:
                shares = self._calculate_line_shares(processed)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            prepared.append(processed)
            line_shares.append(shares)

        return prepared, line_shares

    async def _validate_collect_member_errors(
        self,
        tenant_id: uuid.UUID,
        paid_by: uuid.UUID,
        prepared: list[dict],
        errors: list[str],
    ) -> None:
        """Validate tenant membership of every referenced member."""
        member_ids = {paid_by}
        for item in prepared:
            member_ids.update(item["participant_ids"])
        try:
            await self._validate_tenant_members(tenant_id, member_ids)
        except ValueError as exc:
            errors.append(str(exc))

    def _validate_collect_discount(
        self, discount_amount: int, prepared: list[dict], errors: list[str]
    ) -> int:
        """Normalize the cash-out discount, collecting any error."""
        normalized_discount = 0
        if prepared:
            try:
                normalized_discount = self._normalize_cash_out_discount(
                    discount_amount, prepared
                )
            except ValueError as exc:
                errors.append(str(exc))
        return normalized_discount

    def _validate_reported_shares(
        self,
        prepared: list[dict],
        line_shares: list[dict[str, int]],
        line_items_data: list[dict],
        errors: list[str],
        normalized_discount: int,
    ) -> list[dict[str, int]]:
        """Compute the shares to report, only when every line item was usable."""
        reported_shares: list[dict[str, int]] = []
        if prepared and len(prepared) == len(line_items_data) and not errors:
            reported_shares = self._apply_line_item_discounts_to_line_shares(
                prepared, line_shares
            )
            reported_shares = self._apply_cash_out_discount_to_line_shares(
                reported_shares, normalized_discount
            )
        return reported_shares

    def _validate_line_item_payloads(
        self, prepared: list[dict], reported_shares: list[dict[str, int]]
    ) -> list[dict]:
        """Build the per-line-item response payloads."""
        return [
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "discount_amount": item["discount_amount"],
                "amount": item["amount"],
                "split_type": item["split_type"],
                "shares": [
                    {"member_id": uuid.UUID(member_id), "share_amount": amount}
                    for member_id, amount in shares.items()
                ],
            }
            for item, shares in zip(prepared, reported_shares, strict=False)
        ]

    def _validate_line_item_amounts(
        self,
        quantity: Decimal,
        unit_price: int,
        discount_amount: int,
        subtotal_amount: int,
    ) -> None:
        """Ensure the line item's amounts are usable."""
        if quantity <= 0:
            raise ValueError("Line item quantity must be greater than 0")
        if unit_price <= 0:
            raise ValueError("Line item unit_price must be greater than 0")
        if discount_amount < 0:
            raise ValueError("Line item discount_amount cannot be negative")
        if discount_amount > subtotal_amount:
            raise ValueError("Line item discount_amount cannot exceed line subtotal")
        # The ledger stores int4; an out-of-range value would surface as a
        # driver error (500) instead of a validation message.
        if quantity > MAX_LINE_QUANTITY:
            raise ValueError(
                f"Line item quantity ({quantity:f}) exceeds the maximum of "
                f"{MAX_LINE_QUANTITY:,}"
            )
        assert_amount_within_limits(unit_price, label="Line item unit_price")
        assert_amount_within_limits(subtotal_amount, label="Line item subtotal")

    def _validate_split_configuration(self, item: dict) -> None:
        participant_keys = self._split_participant_keys(item)
        split_type = item["split_type"]

        if split_type == "custom":
            self._validate_custom_split_configuration(
                participant_keys, item["custom_amounts"] or {}
            )

        if split_type == "percentage":
            self._validate_percentage_split_configuration(
                participant_keys, item["percentages"] or {}
            )

    def _split_participant_keys(self, item: dict) -> set[str]:
        """Return the participant ids of a line item as canonical strings."""
        return {str(participant_id) for participant_id in item["participant_ids"]}

    def _validate_custom_split_configuration(
        self, participant_keys: set[str], custom_amounts: dict[str, int]
    ) -> None:
        """Ensure custom split amounts cover every participant, without negatives."""
        if set(custom_amounts) != participant_keys:
            raise ValueError(
                "Custom split amounts must be provided for each selected participant"
            )
        if any(amount < 0 for amount in custom_amounts.values()):
            raise ValueError("Custom split amounts cannot be negative")

    def _validate_percentage_split_configuration(
        self, participant_keys: set[str], percentages: dict[str, int]
    ) -> None:
        """Ensure percentages cover every participant, without negatives."""
        if set(percentages) != participant_keys:
            raise ValueError(
                "Percentages must be provided for each selected participant"
            )
        if any(percentage < 0 for percentage in percentages.values()):
            raise ValueError("Percentages cannot be negative")

    async def _validate_tenant_members(
        self, tenant_id: uuid.UUID, member_ids: set[uuid.UUID]
    ) -> None:
        """Ensure all referenced members exist in the tenant."""
        if not member_ids:
            raise ValueError("At least one member must be assigned to the cash out")

        stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.id.in_(member_ids),
        )
        result = await self.session.execute(stmt)
        found_ids = set(result.scalars().all())
        if found_ids != member_ids:
            raise ValueError("One or more cash out members do not belong to the tenant")
