"""Bounds on the money the ledger stores.

Amounts live in ``Integer`` columns — Postgres ``int4``, whose maximum is
2,147,483,647. Without a bound, a single absurd input (a 3 000 000 000 VND
"court fee", or ``quantity * unit_price`` that overflows) reaches the INSERT
and the driver raises: the caller gets a 500 and the request dies with a
traceback instead of a validation message.

Guard at the boundary, in one place. If the product ever needs larger values,
this is the module to change together with the column types.
"""

from decimal import ROUND_HALF_UP, Decimal

#: Largest amount any single row may carry. Headroom below int4's maximum so
#: intermediate sums (a line subtotal, a member's share) cannot overflow it.
MAX_VND = 2_000_000_000

#: A line item's quantity may be fractional (0.5 kg, 1.5 hours). Three
#: decimals is enough for the units the product uses; the ledger stores it as
#: ``numeric(12,3)``.
LINE_QUANTITY_STEP = Decimal("0.001")

#: Upper bound for a line quantity (used to stop overflow before the INSERT).
MAX_LINE_QUANTITY = 100_000


def parse_quantity(value: object) -> Decimal:
    """Parse a line quantity, rejecting more than three decimal places."""
    try:
        quantity = Decimal(str(value))
    except (ArithmeticError, ValueError) as exc:
        raise ValueError("Line item quantity must be a number") from exc
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("Line item quantity must be greater than 0")
    if quantity != quantity.quantize(LINE_QUANTITY_STEP):
        raise ValueError("Line item quantity supports at most 3 decimal places")
    return quantity


def line_subtotal(quantity: Decimal, unit_price: int) -> int:
    """Quantity times price, rounded half-up to whole VND."""
    return int((quantity * unit_price).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def assert_amount_within_limits(amount: int, *, label: str = "Amount") -> int:
    """Return ``amount`` when it fits the ledger, else raise ``ValueError``."""
    if amount > MAX_VND:
        raise ValueError(
            f"{label} ({amount:,} VND) exceeds the maximum of {MAX_VND:,} VND"
        )
    return amount
