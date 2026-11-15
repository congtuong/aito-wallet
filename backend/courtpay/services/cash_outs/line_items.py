"""Preparing and persisting a cash-out's line items.

Normalizing the raw line items, computing their shares and writing them
(with their per-member splits) to the database.
"""

import uuid

from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.shared.money import line_subtotal, parse_quantity
from courtpay.services.cash_outs.split_normalization import (
    normalize_split_type,
    normalize_split_values,
)


class CashOutLineItemsMixin:
    """Preparing and persisting a cash-out's line items."""

    def _collect_member_ids(
        self, paid_by: uuid.UUID, processed_items: list[dict]
    ) -> set[uuid.UUID]:
        """Collect the payer plus every participant across all line items."""
        all_member_ids = {paid_by}
        for item in processed_items:
            all_member_ids.update(item["participant_ids"])
        return all_member_ids

    def _compute_line_shares_list(
        self, processed_items: list[dict], discount_amount: int
    ) -> list[dict[str, int]]:
        """Compute per-line shares with line-item and cash-out discounts applied."""
        line_shares_list = self._apply_line_item_discounts_to_line_shares(
            processed_items,
            [self._calculate_line_shares(item) for item in processed_items],
        )
        return self._apply_cash_out_discount_to_line_shares(
            line_shares_list,
            discount_amount,
        )

    async def _persist_line_items(
        self,
        cash_out: CashOut,
        processed_items: list[dict],
        line_shares_list: list[dict[str, int]],
    ) -> None:
        """Persist the line items and their per-participant split rows."""
        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            line_item = CashOutLineItem(
                cash_out_id=cash_out.id,
                description=item["description"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                discount_amount=item["discount_amount"],
                amount=item["amount"],
                sort_order=item["sort_order"],
            )
            self.session.add(line_item)
            await self.session.flush()

            for participant_id in item["participant_ids"]:
                self.session.add(
                    CashOutLineSplit(
                        cash_out_line_item_id=line_item.id,
                        member_id=participant_id,
                        share_amount=line_shares[str(participant_id)],
                        slot_count=item["participant_slots"][str(participant_id)],
                    )
                )

    def _prepare_line_item(self, item: dict, index: int) -> dict:
        """Normalize one line item payload and compute its derived amounts.

        Raises ``ValueError`` when the item is not usable. ``index`` is
        the item's position, used as its sort order.
        """
        participant_ids = self._parse_participant_ids(item)
        split_type = normalize_split_type(
            item.get("split_type"), self._split_strategies
        )
        self._validate_participant_slots(
            split_type, item.get("participant_slots"), participant_ids
        )
        participant_slots = self._parse_participant_slots(item, participant_ids)

        quantity = parse_quantity(item["quantity"])
        unit_price = int(item["unit_price"])
        discount_amount = int(item.get("discount_amount", 0) or 0)
        subtotal_amount = line_subtotal(quantity, unit_price)
        self._validate_line_item_amounts(
            quantity, unit_price, discount_amount, subtotal_amount
        )

        processed_item = {
            "description": item["description"],
            "quantity": quantity,
            "unit_price": unit_price,
            "subtotal_amount": subtotal_amount,
            "discount_amount": discount_amount,
            "amount": subtotal_amount - discount_amount,
            "split_type": split_type,
            "participant_ids": participant_ids,
            "participant_slots": participant_slots,
            "custom_amounts": normalize_split_values(item.get("custom_amounts")),
            "percentages": normalize_split_values(item.get("percentages")),
            "sort_order": index,
        }

        self._validate_split_configuration(processed_item)
        return processed_item

    def _parse_participant_ids(self, item: dict) -> list[uuid.UUID]:
        """Parse and validate the participant ids of one line item."""
        participant_ids = [
            uuid.UUID(str(participant_id)) for participant_id in item["participant_ids"]
        ]
        if not participant_ids:
            raise ValueError("Each line item must have at least one participant")
        if len(set(participant_ids)) != len(participant_ids):
            raise ValueError(
                "Duplicate participants are not allowed within a line item"
            )
        return participant_ids

    def _parse_participant_slots(
        self, item: dict, participant_ids: list[uuid.UUID]
    ) -> dict[str, int]:
        """Return the slot count of every participant, defaulting to one."""
        raw_slots = item.get("participant_slots") or {}
        provided = {
            self._slot_member_key(member_id): int(count)
            for member_id, count in raw_slots.items()
        }
        return {
            str(participant_id): provided.get(str(participant_id), 1)
            for participant_id in participant_ids
        }

    def _prepare_line_items(self, line_items_data: list[dict]) -> list[dict]:
        """Normalize line item payloads and compute derived amounts."""
        return [
            self._prepare_line_item(item, index)
            for index, item in enumerate(line_items_data)
        ]

    def _calculate_line_shares(self, item: dict) -> dict[str, int]:
        participant_ids = [
            str(participant_id) for participant_id in item["participant_ids"]
        ]
        strategy = self._split_strategies[item["split_type"]]
        return strategy.calculate(
            item["subtotal_amount"],
            participant_ids,
            self._line_share_config(item),
        )

    def _line_share_config(self, item: dict) -> dict | None:
        """Return the strategy config for one line item, if it needs any."""
        split_type = item["split_type"]
        if split_type == "custom":
            return {"amounts": item["custom_amounts"]}
        if split_type == "percentage":
            return {"percentages": item["percentages"]}
        # Unweighted equal splits keep the original calculation path.
        if any(count != 1 for count in item["participant_slots"].values()):
            return {"slots": item["participant_slots"]}
        return None

    def _line_items_from_cash_out(self, cash_out: CashOut) -> list[dict]:
        return [
            {
                "description": line_item.description,
                "quantity": line_item.quantity,
                "unit_price": line_item.unit_price,
                "subtotal_amount": line_subtotal(
                    line_item.quantity, line_item.unit_price
                ),
                "discount_amount": line_item.discount_amount,
                "amount": line_item.amount,
                "split_type": "equal",
                "participant_ids": [split.member_id for split in line_item.splits],
                "participant_slots": {
                    str(split.member_id): split.slot_count
                    for split in line_item.splits
                    if split.member_id is not None
                },
                "custom_amounts": None,
                "percentages": None,
                "sort_order": line_item.sort_order,
            }
            for line_item in cash_out.line_items
        ]

    def _line_split_map(self, line_item: CashOutLineItem) -> dict[str, int]:
        return {str(split.member_id): split.share_amount for split in line_item.splits}
