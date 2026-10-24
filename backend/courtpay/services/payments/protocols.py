from typing import Protocol, runtime_checkable

from courtpay.schemas.payment import ParsedPayment


@runtime_checkable
class PaymentParser(Protocol):
    """Protocol for payment provider webhook parsers."""

    def parse(self, payload: dict) -> ParsedPayment:
        """Parse raw webhook payload into structured payment data."""
        ...

    def validate(self, payload: dict, secret: str) -> bool:
        """Validate webhook authenticity."""
        ...
