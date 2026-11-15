"""Decimal quantity helpers local to the MCP service.

The MCP service shares the backend database but cannot import the backend
package (service isolation), so the two small rules that keep money honest
live here too: quantities carry at most three decimals, and a line subtotal
is quantity × price rounded half-up to whole VND.
"""

from decimal import ROUND_HALF_UP, Decimal

LINE_QUANTITY_STEP = Decimal("0.001")
MAX_LINE_QUANTITY = 100_000


def _bounded_quantity(quantity: Decimal) -> None:
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("Line item quantity must be greater than 0")
    if quantity > MAX_LINE_QUANTITY:
        raise ValueError("Line item quantity is too large")


def parse_quantity(value: object) -> Decimal:
    """Parse a line quantity, rejecting more than three decimal places."""
    try:
        quantity = Decimal(str(value))
    except (ArithmeticError, ValueError) as exc:
        raise ValueError("Line item quantity must be a number") from exc
    _bounded_quantity(quantity)
    if quantity != quantity.quantize(LINE_QUANTITY_STEP):
        raise ValueError("Line item quantity supports at most 3 decimal places")
    return quantity


def line_subtotal(quantity: Decimal, unit_price: int) -> int:
    """Quantity times price, rounded half-up to whole VND."""
    return int((quantity * unit_price).quantize(Decimal(1), rounding=ROUND_HALF_UP))
