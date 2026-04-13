import pytest

from app.services.payments.sepay import SePayParser


class TestSePayParser:
    """Test suite for SePay webhook parser."""

    def test_sepay_parser_extracts_amount(self):
        """Should extract amount from SePay webhook payload."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "content": "NAP123456",
            "transaction_id": "txn_12345",
            "description": "Payment for NAP123456",
        }

        result = parser.parse(payload)

        assert result.amount == 100000

    def test_sepay_parser_extracts_phone(self):
        """Should extract phone number from content field."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "content": "0123456789",
            "transaction_id": "txn_12345",
            "description": "Payment from 0123456789",
        }

        result = parser.parse(payload)

        assert result.phone == "0123456789"

    def test_sepay_parser_extracts_transaction_id(self):
        """Should extract transaction_id from SePay webhook payload."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "content": "0123456789",
            "transaction_id": "txn_abc123",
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
        payload = {"amount": 100000}  # Missing transaction_id

        with pytest.raises(ValueError, match="Missing required field"):
            parser.parse(payload)

    def test_sepay_parser_validates_with_correct_secret(self):
        """Should return True when secret matches."""
        parser = SePayParser()
        payload = {"secret": "test_secret", "amount": 100000}

        result = parser.validate(payload, "test_secret")

        assert result is True

    def test_sepay_parser_validates_with_incorrect_secret(self):
        """Should return False when secret does not match."""
        parser = SePayParser()
        payload = {"secret": "actual_secret", "amount": 100000}

        result = parser.validate(payload, "wrong_secret")

        assert result is False

    def test_sepay_parser_sets_provider(self):
        """Should set provider to 'sepay' in parsed result."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "content": "0123456789",
            "transaction_id": "txn_123",
            "description": "Payment",
        }

        result = parser.parse(payload)

        assert result.provider == "sepay"

    def test_sepay_parser_extracts_description(self):
        """Should extract description from payload."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "content": "0123456789",
            "transaction_id": "txn_123",
            "description": "Court booking payment",
        }

        result = parser.parse(payload)

        assert result.description == "Court booking payment"

    def test_sepay_parser_handles_missing_optional_fields(self):
        """Should handle missing phone and description gracefully."""
        parser = SePayParser()
        payload = {
            "amount": 100000,
            "transaction_id": "txn_123",
        }

        result = parser.parse(payload)

        assert result.amount == 100000
        assert result.transaction_id == "txn_123"
        assert result.phone is None
        assert result.description is None
