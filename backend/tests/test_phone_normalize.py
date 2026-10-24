"""E.164 phone normalization tests.

Covers parsing of common VN phone formats into the canonical +84xxxxxxxxx
shape used throughout the codebase. Default region is VN.
"""

from courtpay.utils.phone import is_valid_e164, to_e164


# --- to_e164: happy paths ---------------------------------------------------


def test_to_e164_already_in_e164_format_returns_unchanged():
    assert to_e164("+84912345678") == "+84912345678"


def test_to_e164_local_vn_format_with_leading_zero_is_converted():
    assert to_e164("0912345678") == "+84912345678"


def test_to_e164_strips_parens_and_spaces():
    assert to_e164("(+84) 912 345 678") == "+84912345678"


def test_to_e164_strips_internal_spaces():
    assert to_e164("+84 912 345 678") == "+84912345678"


def test_to_e164_strips_dashes():
    assert to_e164("+84-912-345-678") == "+84912345678"


def test_to_e164_local_with_spaces_is_converted():
    assert to_e164("0912 345 678") == "+84912345678"


def test_to_e164_mixed_separators_dashes_and_spaces():
    assert to_e164("+84 912-345-678") == "+84912345678"


# --- to_e164: invalid inputs -----------------------------------------------


def test_to_e164_invalid_garbage_returns_none():
    assert to_e164("not-a-phone") is None


def test_to_e164_empty_string_returns_none():
    assert to_e164("") is None


def test_to_e164_none_input_returns_none():
    assert to_e164(None) is None  # type: ignore[arg-type]


# --- is_valid_e164 ----------------------------------------------------------


def test_is_valid_e164_accepts_canonical_form():
    assert is_valid_e164("+84912345678") is True


def test_is_valid_e164_rejects_local_format():
    assert is_valid_e164("0912345678") is False
