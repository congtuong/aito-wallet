"""Field-level checks on a cash-out draft.

The checks a cash-out draft must pass before it is written: the line items,
the split configuration and the reported shares.
"""

import uuid
from decimal import Decimal
from sqlalchemy import select
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.line_item_slots import MAX_TOTAL_SLOTS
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

    def _confirmed_total_error(
        self, computed_total: int, confirmed_total: int | None
    ) -> str | None:
        """Return the mismatch message when the confirmed total differs."""
        if confirmed_total is None:
            return None
        if int(confirmed_total) == computed_total:
            return None
        return (
            f"line_items minus discount_amount add up to {computed_total:,} VND but "
            f"total_amount is {int(confirmed_total):,} VND. Fix the rows/total_amount; "
            "do not add a VAT row or invent a balancing row - ask the user which "
            "amount is right."
        )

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

    def _validate_participant_slots(
        self,
        split_type: str,
        raw_slots: dict | None,
        participant_ids: list[uuid.UUID],
    ) -> None:
        """Reject slots outside an equal split or outside the allowed shape."""
        if raw_slots is None:
            return
        if split_type != "equal":
            raise ValueError("participant_slots is only supported for equal splits")
        self._validate_slot_entries(
            raw_slots, {str(participant_id) for participant_id in participant_ids}
        )

    def _validate_slot_entries(
        self, raw_slots: dict, participant_keys: set[str]
    ) -> None:
        """Ensure every slot names a participant and stays within the cap."""
        if not isinstance(raw_slots, dict):
            raise ValueError(
                "participant_slots must map participant ids to slot counts"
            )

        total_slots = 0
        for member_id, count in raw_slots.items():
            if self._slot_member_key(member_id) not in participant_keys:
                raise ValueError(
                    f"participant_slots contains a non-participant: {member_id}"
                )
            self._assert_slot_count(member_id, count)
            total_slots += count

        missing = len(participant_keys - set(raw_slots))
        if total_slots + missing > MAX_TOTAL_SLOTS:
            raise ValueError(f"Total slots cannot exceed {MAX_TOTAL_SLOTS}")

    def _slot_member_key(self, member_id: object) -> str:
        """Canonicalise a slot key so it compares with a participant id."""
        try:
            return str(uuid.UUID(str(member_id)))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(
                f"participant_slots contains an invalid member id: {member_id}"
            ) from exc

    def _assert_slot_count(self, member_id: object, count: object) -> None:
        # ``bool`` is an ``int`` subclass: ``True`` must not mean one slot.
        if (
            isinstance(count, bool)
            or not isinstance(count, int)
            or count < 1
            or count > MAX_TOTAL_SLOTS
        ):
            raise ValueError(
                f"participant_slots[{member_id}] must be an integer between "
                f"1 and {MAX_TOTAL_SLOTS}"
            )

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
