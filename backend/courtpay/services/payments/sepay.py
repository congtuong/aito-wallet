"""SePay webhook parser implementation."""

import hmac

from courtpay.schemas.payment import ParsedPayment


class SePayParser:
    """Parser for SePay payment gateway webhooks.

    SePay sends webhooks with transaction details including:
    - id: Unique transaction identifier
    - transferAmount: Transaction amount in VND
    - content: Transaction content (may contain phone number)
    - description: Transaction description
    - transferType: 'in' for money in, 'out' for money out
    """

    REQUIRED_FIELDS = {"id", "transferAmount", "transferType"}
    OPTIONAL_FIELDS = {"content", "description"}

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

        # Only process 'in' (money in) transactions
        if payload["transferType"] != "in":
            raise ValueError(f"Unsupported transferType: {payload['transferType']}")

        # Extract phone from content if present
        phone = self._extract_phone(payload.get("content"))

        return ParsedPayment(
            amount=int(payload["transferAmount"]),
            phone=phone,
            content=payload.get("content"),
            description=payload.get("description"),
            code=payload.get("code"),
            transaction_id=str(payload["id"]),
            provider="sepay",
        )

    def validate(self, payload: dict, secret: str) -> bool:
        """Validate SePay webhook authenticity.

        SePay typically sends 'Apikey API_KEY' in the Authorization header.

        Args:
            payload: Raw webhook payload (may contain 'auth_header' if passed by service)
            secret: Expected API Key stored in our system

        Returns:
            True if valid, False otherwise
        """
        auth_header = payload.get("auth_header")
        if not auth_header or not secret:
            return False

        # SePay documentation says: "Authorization":"Apikey API_KEY_CUA_BAN".
        # Constant-time compare: a key must not be recoverable byte by byte from
        # response timing.
        expected = f"Apikey {secret}"
        return hmac.compare_digest(str(auth_header), expected)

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
