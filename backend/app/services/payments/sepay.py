"""SePay webhook parser implementation."""

from app.schemas.payment import ParsedPayment
from app.services.payments.protocols import PaymentParser


class SePayParser:
    """Parser for SePay payment gateway webhooks.

    SePay sends webhooks with transaction details including:
    - amount: Transaction amount in VND
    - content: Transaction content (may contain phone number)
    - transaction_id: Unique transaction identifier
    - description: Transaction description
    - secret: Webhook secret for validation
    """

    REQUIRED_FIELDS = {"amount", "transaction_id"}
    OPTIONAL_FIELDS = {"content", "description", "secret"}

    def parse(self, payload: dict) -> ParsedPayment:
        """Parse raw SePay webhook payload into structured payment data.

        Args:
            payload: Raw webhook payload from SePay

        Returns:
            ParsedPayment with extracted data

        Raises:
            ValueError: If payload is invalid or missing required fields
        """
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a dictionary")

        missing = self.REQUIRED_FIELDS - payload.keys()
        if missing:
            raise ValueError(f"Missing required field(s): {', '.join(missing)}")

        # Extract phone from content if present
        phone = self._extract_phone(payload.get("content"))

        return ParsedPayment(
            amount=int(payload["amount"]),
            phone=phone,
            description=payload.get("description"),
            transaction_id=str(payload["transaction_id"]),
            provider="sepay",
        )

    def validate(self, payload: dict, secret: str) -> bool:
        """Validate SePay webhook authenticity.

        Args:
            payload: Raw webhook payload
            secret: Expected webhook secret

        Returns:
            True if valid, False otherwise
        """
        if not isinstance(payload, dict):
            return False

        payload_secret = payload.get("secret")
        return payload_secret == secret

    def _extract_phone(self, content: str | None) -> str | None:
        """Extract phone number from content string.

        Args:
            content: Content string that may contain phone number

        Returns:
            Phone number if found, None otherwise
        """
        if not content:
            return None

        # Remove whitespace and check if content looks like a phone number
        content = content.strip()
        if content.isdigit() and 9 <= len(content) <= 11:
            return content
        return None
