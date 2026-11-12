"""The share arithmetic of a cash-out.

The totals, the discounts and the per-member adjustments that turn the
line items into each member's share.
"""

import uuid
from courtpay.models.cash_out import CashOut
from courtpay.shared.money import assert_amount_within_limits


class CashOutSharesMixin:
    """The share arithmetic of a cash-out."""

    def _normalize_cash_out_discount(
        self, discount_amount: int | None, processed_items: list[dict]
    ) -> int:
        normalized = int(discount_amount or 0)
        if normalized < 0:
            raise ValueError("Cash out discount_amount cannot be negative")

        max_discount = sum(item["amount"] for item in processed_items)
        if normalized > max_discount:
            raise ValueError(
                "Cash out discount_amount cannot exceed remaining total after line discounts"
            )

        return normalized

    def _calculate_cash_out_total(
        self, processed_items: list[dict], discount_amount: int
    ) -> int:
        total = sum(item["amount"] for item in processed_items) - discount_amount
        return assert_amount_within_limits(total, label="Cash out total")

    def _apply_line_item_discounts_to_line_shares(
        self,
        processed_items: list[dict],
        line_shares_list: list[dict[str, int]],
    ) -> list[dict[str, int]]:
        adjusted_line_shares = []
        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            adjusted_line_shares.append(
                self._apply_cash_out_discount_to_line_shares(
                    [
                        {
                            member_id: share_amount
                            for member_id, share_amount in line_shares.items()
                        }
                    ],
                    item["discount_amount"],
                )[0]
            )
        return adjusted_line_shares

    def _apply_cash_out_discount_to_line_shares(
        self,
        line_shares_list: list[dict[str, int]],
        discount_amount: int,
    ) -> list[dict[str, int]]:
        if discount_amount == 0:
            return line_shares_list

        member_totals = self._aggregate_member_totals(line_shares_list)

        gross_total = sum(member_totals.values())
        if gross_total <= 0:
            return line_shares_list

        member_adjustments = self._compute_member_adjustments(
            member_totals, discount_amount, gross_total
        )

        adjusted_line_shares = [
            {member_id: share_amount for member_id, share_amount in line_shares.items()}
            for line_shares in line_shares_list
        ]
        self._apply_member_adjustments_to_line_shares(
            adjusted_line_shares, member_adjustments
        )

        return adjusted_line_shares

    def _aggregate_member_totals(
        self, line_shares_list: list[dict[str, int]]
    ) -> dict[str, int]:
        """Sum each member's share across every line item."""
        member_totals: dict[str, int] = {}
        for line_shares in line_shares_list:
            for member_id, share_amount in line_shares.items():
                member_totals[member_id] = (
                    member_totals.get(member_id, 0) + share_amount
                )
        return member_totals

    def _compute_member_adjustments(
        self,
        member_totals: dict[str, int],
        discount_amount: int,
        gross_total: int,
    ) -> dict[str, int]:
        """Split the discount across members, distributing the remainder."""
        member_adjustments: dict[str, int] = {}
        assigned_adjustment = 0
        ordered_member_ids = sorted(member_totals)
        for member_id in ordered_member_ids:
            member_adjustment = (
                member_totals[member_id] * discount_amount // gross_total
            )
            member_adjustments[member_id] = member_adjustment
            assigned_adjustment += member_adjustment

        remainder = discount_amount - assigned_adjustment
        self._distribute_adjustment_remainder(
            member_adjustments, ordered_member_ids, remainder
        )

        return member_adjustments

    def _distribute_adjustment_remainder(
        self,
        member_adjustments: dict[str, int],
        ordered_member_ids: list[str],
        remainder: int,
    ) -> None:
        """Hand the leftover adjustment out one unit at a time."""
        step = 1 if remainder > 0 else -1
        while remainder != 0:
            for member_id in ordered_member_ids:
                if remainder == 0:
                    break
                member_adjustments[member_id] += step
                remainder -= step

    def _apply_member_adjustments_to_line_shares(
        self,
        adjusted_line_shares: list[dict[str, int]],
        member_adjustments: dict[str, int],
    ) -> None:
        """Apply each member's adjustment across their line-item shares."""
        remaining_member_adjustments = dict(member_adjustments)
        for line_shares in adjusted_line_shares:
            for member_id in sorted(line_shares):
                adjustment = remaining_member_adjustments.get(member_id, 0)
                if adjustment == 0:
                    continue
                if adjustment > 0:
                    applied_adjustment = min(line_shares[member_id], adjustment)
                    line_shares[member_id] -= applied_adjustment
                else:
                    applied_adjustment = adjustment
                    line_shares[member_id] -= applied_adjustment
                remaining_member_adjustments[member_id] -= applied_adjustment

    def get_member_shares(self, cash_out: CashOut) -> list[dict[str, uuid.UUID | int]]:
        """Return derived cash-out member shares."""
        shares: dict[uuid.UUID, int] = {}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                shares[split.member_id] = (
                    shares.get(split.member_id, 0) + split.share_amount
                )

        return [
            {
                "cash_out_id": cash_out.id,
                "member_id": member_id,
                "share_amount": amount,
            }
            for member_id, amount in sorted(
                shares.items(), key=lambda item: str(item[0])
            )
        ]
