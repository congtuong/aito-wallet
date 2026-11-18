import pytest
from pydantic import ValidationError

from courtpay.schemas.auth import UserBankAccountUpdate
from courtpay.services.payments.bank_list import bank_code_for_bin
from courtpay.utils.payment_links import normalize_momo_link


def test_bank_code_is_the_launcher_code_not_the_bin():
    assert bank_code_for_bin("970436") == "vcb"
    assert bank_code_for_bin("970422") == "mb"
    assert bank_code_for_bin("999999") is None
    assert bank_code_for_bin(None) is None


def test_momo_link_accepts_the_wallet_hosts():
    assert (
        normalize_momo_link("https://nhantien.momo.vn/0901234567")
        == "https://nhantien.momo.vn/0901234567"
    )
    assert normalize_momo_link(" https://momo.vn/pay ") == "https://momo.vn/pay"
    assert normalize_momo_link("   ") is None


@pytest.mark.parametrize(
    "link",
    [
        "http://nhantien.momo.vn/0901234567",  # not https
        "https://momo.vn.evil.example/pay",  # lookalike host
        "https://evil.example/momo.vn",  # host is not MoMo
        "https://user:pass@momo.vn/pay",  # credentials  # pragma: allowlist secret
        "javascript:alert(1)",
    ],
)
def test_momo_link_rejects_anything_else(link):
    with pytest.raises(ValueError):
        normalize_momo_link(link)


def test_schema_normalizes_blank_momo_link():
    model = UserBankAccountUpdate(momo_link="")
    assert model.momo_link is None

    with pytest.raises(ValidationError):
        UserBankAccountUpdate(momo_link="https://momo.vn.evil.example/pay")


def test_bank_app_id_is_normalized_and_shape_checked():
    from courtpay.utils.payment_links import normalize_bank_app_id

    assert normalize_bank_app_id(" MB ") == "mb"
    assert normalize_bank_app_id("vib-2") == "vib-2"
    assert normalize_bank_app_id("") is None
    assert normalize_bank_app_id(None) is None
    for bad in ("momo://x", "MB & am=1", "../etc", "a" * 21):
        with pytest.raises(ValueError):
            normalize_bank_app_id(bad)
