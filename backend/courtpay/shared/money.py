"""Bounds on the money the ledger stores.

Amounts live in ``Integer`` columns — Postgres ``int4``, whose maximum is
2,147,483,647. Without a bound, a single absurd input (a 3 000 000 000 VND
"court fee", or ``quantity * unit_price`` that overflows) reaches the INSERT
and the driver raises: the caller gets a 500 and the request dies with a
traceback instead of a validation message.

Guard at the boundary, in one place. If the product ever needs larger values,
this is the module to change together with the column types.
"""

#: Largest amount any single row may carry. Headroom below int4's maximum so
#: intermediate sums (a line subtotal, a member's share) cannot overflow it.
MAX_VND = 2_000_000_000

#: A line item's quantity is a count, not money; it exists to multiply a price.
MAX_LINE_QUANTITY = 100_000


def assert_amount_within_limits(amount: int, *, label: str = "Amount") -> int:
    """Return ``amount`` when it fits the ledger, else raise ``ValueError``."""
    if amount > MAX_VND:
        raise ValueError(
            f"{label} ({amount:,} VND) exceeds the maximum of {MAX_VND:,} VND"
        )
    return amount
