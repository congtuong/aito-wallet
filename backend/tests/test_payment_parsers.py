import pytest

from courtpay.services.payments.sepay import SePayParser


class TestSePayParser:
    """Test suite for SePay webhook parser."""

    def test_sepay_parser_extracts_amount(self):
        """Should extract transferAmount from SePay webhook payload."""
        parser = SePayParser()
        payload = {
            "transferAmount": 100000,
            "content": "NAP123456",
            "id": "92704",
            "transferType": "in",
            "description": "Payment for NAP123456",
        }

        result = parser.parse(payload)

        assert result.amount == 100000

    def test_sepay_parser_extracts_phone(self):
        """Should extract phone number from content field."""
        parser = SePayParser()
        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "12345",
            "transferType": "in",
            "description": "Payment from 0123456789",
        }

        result = parser.parse(payload)

        assert result.phone == "0123456789"

    def test_sepay_parser_extracts_transaction_id(self):
        """Should extract id from SePay webhook payload."""
        parser = SePayParser()
        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_abc123",
            "transferType": "in",
            "description": "Payment",
        }

        result = parser.parse(payload)

        assert result.transaction_id == "txn_abc123"

    def test_sepay_parser_invalid_payload_raises(self):
        """Should raise ValueError when payload is not a dict."""
        parser = SePayParser()

        with pytest.raises(ValueError, match="Payload must be a dictionary"):
            parser.parse("invalid_payload")

    def test_sepay_parser_missing_fields_raises(self):
        """Should raise ValueError when required fields are missing."""
        parser = SePayParser()
        payload = {"transferAmount": 100000}  # Missing id and transferType

        with pytest.raises(ValueError, match="Missing required field"):
            parser.parse(payload)

    def test_sepay_parser_unsupported_transfer_type_raises(self):
        """Should raise ValueError for 'out' transactions."""
        parser = SePayParser()
        payload = {
            "transferAmount": 100000,
            "id": "12345",
            "transferType": "out",
        }

        with pytest.raises(ValueError, match="Unsupported transferType"):
            parser.parse(payload)

    def test_sepay_parser_validates_with_correct_auth_header(self):
        """Should return True when Authorization header matches."""
        parser = SePayParser()
        secret = "test_api_key"  # pragma: allowlist secret
        payload = {"auth_header": f"Apikey {secret}"}

        result = parser.validate(payload, secret)

        assert result is True

    def test_sepay_parser_validates_with_incorrect_auth_header(self):
        """Should return False when Authorization header does not match."""
        parser = SePayParser()
        secret = "correct_key"  # pragma: allowlist secret
        payload = {"auth_header": "Apikey wrong_key"}

        result = parser.validate(payload, secret)

        assert result is False

    def test_sepay_parser_validates_fails_with_missing_header(self):
        """Should return False when Authorization header is missing."""
        parser = SePayParser()
        payload = {}

        result = parser.validate(payload, "any_secret")

        assert result is False

    def test_sepay_parser_sets_provider(self):
        """Should set provider to 'sepay' in parsed result."""
        parser = SePayParser()
        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_123",
            "transferType": "in",
            "description": "Payment",
        }

        result = parser.parse(payload)

        assert result.provider == "sepay"
