"""VietQR EMV builder — generates EMV QR strings for Vietnamese banking apps.

No external API calls. The EMV string is rendered as a QR image by the frontend.
"""

import re
import uuid


BANK_LIST = [
    {
        "id": 17,
        "name": "Ngân hàng TMCP Công thương Việt Nam",
        "code": "ICB",
        "bin": "970415",
        "shortName": "VietinBank",
    },
    {
        "id": 43,
        "name": "Ngân hàng TMCP Ngoại Thương Việt Nam",
        "code": "VCB",
        "bin": "970436",
        "shortName": "Vietcombank",
    },
    {
        "id": 4,
        "name": "Ngân hàng TMCP Đầu tư và Phát triển Việt Nam",
        "code": "BIDV",
        "bin": "970418",
        "shortName": "BIDV",
    },
    {
        "id": 42,
        "name": "Ngân hàng Nông nghiệp và Phát triển Nông thôn Việt Nam",
        "code": "VBA",
        "bin": "970405",
        "shortName": "Agribank",
    },
    {
        "id": 26,
        "name": "Ngân hàng TMCP Phương Đông",
        "code": "OCB",
        "bin": "970448",
        "shortName": "OCB",
    },
    {
        "id": 21,
        "name": "Ngân hàng TMCP Quân đội",
        "code": "MB",
        "bin": "970422",
        "shortName": "MBBank",
    },
    {
        "id": 38,
        "name": "Ngân hàng TMCP Kỹ thương Việt Nam",
        "code": "TCB",
        "bin": "970407",
        "shortName": "Techcombank",
    },
    {
        "id": 2,
        "name": "Ngân hàng TMCP Á Châu",
        "code": "ACB",
        "bin": "970416",
        "shortName": "ACB",
    },
    {
        "id": 47,
        "name": "Ngân hàng TMCP Việt Nam Thịnh Vượng",
        "code": "VPB",
        "bin": "970432",
        "shortName": "VPBank",
    },
    {
        "id": 39,
        "name": "Ngân hàng TMCP Tiên Phong",
        "code": "TPB",
        "bin": "970423",
        "shortName": "TPBank",
    },
    {
        "id": 36,
        "name": "Ngân hàng TMCP Sài Gòn Thương Tín",
        "code": "STB",
        "bin": "970403",
        "shortName": "Sacombank",
    },
    {
        "id": 12,
        "name": "Ngân hàng TMCP Phát triển Thành phố Hồ Chí Minh",
        "code": "HDB",
        "bin": "970437",
        "shortName": "HDBank",
    },
    {
        "id": 44,
        "name": "Ngân hàng TMCP Bản Việt",
        "code": "VCCB",
        "bin": "970454",
        "shortName": "VietCapitalBank",
    },
    {
        "id": 31,
        "name": "Ngân hàng TMCP Sài Gòn",
        "code": "SCB",
        "bin": "970429",
        "shortName": "SCB",
    },
    {
        "id": 45,
        "name": "Ngân hàng TMCP Quốc tế Việt Nam",
        "code": "VIB",
        "bin": "970441",
        "shortName": "VIB",
    },
    {
        "id": 35,
        "name": "Ngân hàng TMCP Sài Gòn - Hà Nội",
        "code": "SHB",
        "bin": "970443",
        "shortName": "SHB",
    },
    {
        "id": 10,
        "name": "Ngân hàng TMCP Xuất Nhập khẩu Việt Nam",
        "code": "EIB",
        "bin": "970431",
        "shortName": "Eximbank",
    },
    {
        "id": 22,
        "name": "Ngân hàng TMCP Hàng Hải Việt Nam",
        "code": "MSB",
        "bin": "970426",
        "shortName": "MSB",
    },
    {
        "id": 53,
        "name": "TMCP Việt Nam Thịnh Vượng - Ngân hàng số CAKE by VPBank",
        "code": "CAKE",
        "bin": "546034",
        "shortName": "CAKE",
    },
    {
        "id": 54,
        "name": "TMCP Việt Nam Thịnh Vượng - Ngân hàng số Ubank by VPBank",
        "code": "Ubank",
        "bin": "546035",
        "shortName": "Ubank",
    },
    {
        "id": 57,
        "name": "Tổng Công ty Dịch vụ số Viettel - Chi nhánh tập đoàn công nghiệp viễn thông Quân Đội",
        "code": "VTLMONEY",
        "bin": "971005",
        "shortName": "ViettelMoney",
    },
    {
        "id": 58,
        "name": "Ngân hàng số Timo by Ban Viet Bank (Timo by Ban Viet Bank)",
        "code": "TIMO",
        "bin": "963388",
        "shortName": "Timo",
    },
    {
        "id": 56,
        "name": "VNPT Money",
        "code": "VNPTMONEY",
        "bin": "971011",
        "shortName": "VNPTMoney",
    },
    {
        "id": 34,
        "name": "Ngân hàng TMCP Sài Gòn Công Thương",
        "code": "SGICB",
        "bin": "970400",
        "shortName": "SaigonBank",
    },
    {
        "id": 3,
        "name": "Ngân hàng TMCP Bắc Á",
        "code": "BAB",
        "bin": "970409",
        "shortName": "BacABank",
    },
    {
        "id": 64,
        "name": "Ngân hàng TMCP Đại Chúng Việt Nam Ngân hàng số",
        "code": "PVDB",
        "bin": "971133",
        "shortName": "PVcomBank Pay",
    },
    {
        "id": 30,
        "name": "Ngân hàng TMCP Đại Chúng Việt Nam",
        "code": "PVCB",
        "bin": "970412",
        "shortName": "PVcomBank",
    },
    {
        "id": 27,
        "name": "Ngân hàng TNHH MTV Việt Nam Hiện Đại",
        "code": "MBV",
        "bin": "970414",
        "shortName": "MBV",
    },
    {
        "id": 24,
        "name": "Ngân hàng TMCP Quốc Dân",
        "code": "NCB",
        "bin": "970419",
        "shortName": "NCB",
    },
    {
        "id": 37,
        "name": "Ngân hàng TNHH MTV Shinhan Việt Nam",
        "code": "SHBVN",
        "bin": "970424",
        "shortName": "ShinhanBank",
    },
    {
        "id": 1,
        "name": "Ngân hàng TMCP An Bình",
        "code": "ABB",
        "bin": "970425",
        "shortName": "ABBANK",
    },
    {
        "id": 41,
        "name": "Ngân hàng TMCP Việt Á",
        "code": "VAB",
        "bin": "970427",
        "shortName": "VietABank",
    },
    {
        "id": 23,
        "name": "Ngân hàng TMCP Nam Á",
        "code": "NAB",
        "bin": "970428",
        "shortName": "NamABank",
    },
    {
        "id": 29,
        "name": "Ngân hàng TMCP Thịnh vượng và Phát triển",
        "code": "PGB",
        "bin": "970430",
        "shortName": "PGBank",
    },
    {
        "id": 46,
        "name": "Ngân hàng TMCP Việt Nam Thương Tín",
        "code": "VIETBANK",
        "bin": "970433",
        "shortName": "VietBank",
    },
    {
        "id": 5,
        "name": "Ngân hàng TMCP Bảo Việt",
        "code": "BVB",
        "bin": "970438",
        "shortName": "BaoVietBank",
    },
    {
        "id": 33,
        "name": "Ngân hàng TMCP Đông Nam Á",
        "code": "SEAB",
        "bin": "970440",
        "shortName": "SeABank",
    },
    {
        "id": 52,
        "name": "Ngân hàng Hợp tác xã Việt Nam",
        "code": "COOPBANK",
        "bin": "970446",
        "shortName": "COOPBANK",
    },
    {
        "id": 20,
        "name": "Ngân hàng TMCP Lộc Phát Việt Nam",
        "code": "LPB",
        "bin": "970449",
        "shortName": "LPBank",
    },
    {
        "id": 19,
        "name": "Ngân hàng TMCP Kiên Long",
        "code": "KLB",
        "bin": "970452",
        "shortName": "KienLongBank",
    },
    {
        "id": 55,
        "name": "Ngân hàng Đại chúng TNHH Kasikornbank",
        "code": "KBank",
        "bin": "668888",
        "shortName": "KBank",
    },
    {
        "id": 62,
        "name": "Công ty Tài chính TNHH MTV Mirae Asset (Việt Nam)",
        "code": "MAFC",
        "bin": "977777",
        "shortName": "MAFC",
    },
    {
        "id": 61,
        "name": "Ngân hàng KEB Hana – Chi nhánh Hà Nội",
        "code": "KEBHANAHN",
        "bin": "970467",
        "shortName": "KEBHANAHN",
    },
    {
        "id": 60,
        "name": "Ngân hàng KEB Hana – Chi nhánh Thành phố Hồ Chí Minh",
        "code": "KEBHANAHCM",
        "bin": "970466",
        "shortName": "KEBHanaHCM",
    },
    {
        "id": 59,
        "name": "Ngân hàng Citibank, N.A. - Chi nhánh Hà Nội",
        "code": "CITIBANK",
        "bin": "533948",
        "shortName": "Citibank",
    },
    {
        "id": 63,
        "name": "Ngân hàng Chính sách Xã hội",
        "code": "VBSP",
        "bin": "999888",
        "shortName": "VBSP",
    },
    {
        "id": 6,
        "name": "Ngân hàng Thương mại TNHH MTV Xây dựng Việt Nam",
        "code": "CBB",
        "bin": "970444",
        "shortName": "CBBank",
    },
    {
        "id": 7,
        "name": "Ngân hàng TNHH MTV CIMB Việt Nam",
        "code": "CIMB",
        "bin": "422589",
        "shortName": "CIMB",
    },
    {
        "id": 8,
        "name": "DBS Bank Ltd - Chi nhánh Thành phố Hồ Chí Minh",
        "code": "DBS",
        "bin": "796500",
        "shortName": "DBSBank",
    },
    {
        "id": 9,
        "name": "Ngân hàng TNHH MTV Số Vikki",
        "code": "Vikki",
        "bin": "970406",
        "shortName": "Vikki",
    },
    {
        "id": 28,
        "name": "Ngân hàng TNHH MTV Public Việt Nam",
        "code": "PBVN",
        "bin": "970439",
        "shortName": "PublicBank",
    },
    {
        "id": 51,
        "name": "Ngân hàng Kookmin - Chi nhánh Thành phố Hồ Chí Minh",
        "code": "KBHCM",
        "bin": "970463",
        "shortName": "KookminHCM",
    },
    {
        "id": 50,
        "name": "Ngân hàng Kookmin - Chi nhánh Hà Nội",
        "code": "KBHN",
        "bin": "970462",
        "shortName": "KookminHN",
    },
    {
        "id": 49,
        "name": "Ngân hàng TNHH MTV Woori Việt Nam",
        "code": "WVN",
        "bin": "970457",
        "shortName": "Woori",
    },
    {
        "id": 48,
        "name": "Ngân hàng Liên doanh Việt - Nga",
        "code": "VRB",
        "bin": "970421",
        "shortName": "VRB",
    },
    {
        "id": 11,
        "name": "Ngân hàng Thương mại TNHH MTV Dầu Khí Toàn Cầu",
        "code": "GPB",
        "bin": "970408",
        "shortName": "GPBank",
    },
    {
        "id": 13,
        "name": "Ngân hàng TNHH MTV Hong Leong Việt Nam",
        "code": "HLBVN",
        "bin": "970442",
        "shortName": "HongLeong",
    },
    {
        "id": 14,
        "name": "Ngân hàng TNHH MTV HSBC (Việt Nam)",
        "code": "HSBC",
        "bin": "458761",
        "shortName": "HSBC",
    },
    {
        "id": 15,
        "name": "Ngân hàng Công nghiệp Hàn Quốc - Chi nhánh Hà Nội",
        "code": "IBK - HN",
        "bin": "970455",
        "shortName": "IBKHN",
    },
    {
        "id": 16,
        "name": "Ngân hàng Công nghiệp Hàn Quốc - Chi nhánh TP. Hồ Chí Minh",
        "code": "IBK - HCM",
        "bin": "970456",
        "shortName": "IBKHCM",
    },
    {
        "id": 25,
        "name": "Ngân hàng Nonghyup - Chi nhánh Hà Nội",
        "code": "NHB HN",
        "bin": "801011",
        "shortName": "Nonghyup",
    },
    {
        "id": 40,
        "name": "Ngân hàng United Overseas - Chi nhánh TP. Hồ Chí Minh",
        "code": "UOB",
        "bin": "970458",
        "shortName": "UnitedOverseas",
    },
    {
        "id": 18,
        "name": "Ngân hàng TNHH Indovina",
        "code": "IVB",
        "bin": "970434",
        "shortName": "IndovinaBank",
    },
    {
        "id": 32,
        "name": "Ngân hàng TNHH MTV Standard Chartered Bank Việt Nam",
        "code": "SCVN",
        "bin": "970410",
        "shortName": "StandardChartered",
    },
]


def get_bin_code(identifier: str) -> str:
    for bank in BANK_LIST:
        if bank["bin"] == identifier or bank["shortName"] == identifier:
            return bank["bin"]
    raise ValueError(f"Bank not found: {identifier}")


def get_bank_name(bin_code: str) -> str:
    for bank in BANK_LIST:
        if bank["bin"] == bin_code:
            return bank["name"]
    return "Unknown Bank"


TRANSFER_CONTENT_PREFIX = "BM"
TRANSFER_CONTENT_PATTERN = re.compile(rf"{TRANSFER_CONTENT_PREFIX}[0-9A-F]{{32}}")

SETTLEMENT_CONTENT_PREFIX = "STL"
SETTLEMENT_CONTENT_PATTERN = re.compile(rf"{SETTLEMENT_CONTENT_PREFIX}[0-9A-F]{{32}}")


def parse_transfer_content(content: str) -> uuid.UUID | None:
    if not content.startswith(TRANSFER_CONTENT_PREFIX):
        return None

    raw_request_id = content[len(TRANSFER_CONTENT_PREFIX) :]
    if len(raw_request_id) != 32:
        return None

    try:
        return uuid.UUID(hex=raw_request_id)
    except ValueError:
        return None


def extract_transfer_content(text: str | None) -> str | None:
    if not text:
        return None

    match = TRANSFER_CONTENT_PATTERN.search(text.upper())
    if not match:
        return None

    return match.group(0)


def parse_settlement_content(content: str) -> uuid.UUID | None:
    """Parse settlement batch ID from content with STL prefix."""
    if not content.startswith(SETTLEMENT_CONTENT_PREFIX):
        return None

    raw_id = content[len(SETTLEMENT_CONTENT_PREFIX) :]
    if len(raw_id) != 32:
        return None

    try:
        return uuid.UUID(hex=raw_id)
    except ValueError:
        return None


def extract_settlement_content(text: str | None) -> str | None:
    """Extract STL-prefixed content from webhook text."""
    if not text:
        return None

    match = SETTLEMENT_CONTENT_PATTERN.search(text.upper())
    if not match:
        return None

    return match.group(0)


# ── EMV QR builder ──────────────────────────────────────────────────────────

_CRC_TABLE = [
    0x0000,
    0x1021,
    0x2042,
    0x3063,
    0x4084,
    0x50A5,
    0x60C6,
    0x70E7,
    0x8108,
    0x9129,
    0xA14A,
    0xB16B,
    0xC18C,
    0xD1AD,
    0xE1CE,
    0xF1EF,
    0x1231,
    0x0210,
    0x3273,
    0x2252,
    0x52B5,
    0x4294,
    0x72F7,
    0x62D6,
    0x9339,
    0x8318,
    0xB37B,
    0xA35A,
    0xD3BD,
    0xC39C,
    0xF3FF,
    0xE3DE,
    0x2462,
    0x3443,
    0x0420,
    0x1401,
    0x64E6,
    0x74C7,
    0x44A4,
    0x5485,
    0xA56A,
    0xB54B,
    0x8528,
    0x9509,
    0xE5EE,
    0xF5CF,
    0xC5AC,
    0xD58D,
    0x3653,
    0x2672,
    0x1611,
    0x0630,
    0x76D7,
    0x66F6,
    0x5695,
    0x46B4,
    0xB75B,
    0xA77A,
    0x9719,
    0x8738,
    0xF7DF,
    0xE7FE,
    0xD79D,
    0xC7BC,
    0x48C4,
    0x58E5,
    0x6886,
    0x78A7,
    0x0840,
    0x1861,
    0x2802,
    0x3823,
    0xC9CC,
    0xD9ED,
    0xE98E,
    0xF9AF,
    0x8948,
    0x9969,
    0xA90A,
    0xB92B,
    0x5AF5,
    0x4AD4,
    0x7AB7,
    0x6A96,
    0x1A71,
    0x0A50,
    0x3A33,
    0x2A12,
    0xDBFD,
    0xCBDC,
    0xFBBF,
    0xEB9E,
    0x9B79,
    0x8B58,
    0xBB3B,
    0xAB1A,
    0x6CA6,
    0x7C87,
    0x4CE4,
    0x5CC5,
    0x2C22,
    0x3C03,
    0x0C60,
    0x1C41,
    0xEDAE,
    0xFD8F,
    0xCDEC,
    0xDDCD,
    0xAD2A,
    0xBD0B,
    0x8D68,
    0x9D49,
    0x7E97,
    0x6EB6,
    0x5ED5,
    0x4EF4,
    0x3E13,
    0x2E32,
    0x1E51,
    0x0E70,
    0xFF9F,
    0xEFBE,
    0xDFDD,
    0xCFFC,
    0xBF1B,
    0xAF3A,
    0x9F59,
    0x8F78,
    0x9188,
    0x81A9,
    0xB1CA,
    0xA1EB,
    0xD10C,
    0xC12D,
    0xF14E,
    0xE16F,
    0x1080,
    0x00A1,
    0x30C2,
    0x20E3,
    0x5004,
    0x4025,
    0x7046,
    0x6067,
    0x83B9,
    0x9398,
    0xA3FB,
    0xB3DA,
    0xC33D,
    0xD31C,
    0xE37F,
    0xF35E,
    0x02B1,
    0x1290,
    0x22F3,
    0x32D2,
    0x4235,
    0x5214,
    0x6277,
    0x7256,
    0xB5EA,
    0xA5CB,
    0x95A8,
    0x8589,
    0xF56E,
    0xE54F,
    0xD52C,
    0xC50D,
    0x34E2,
    0x24C3,
    0x14A0,
    0x0481,
    0x7466,
    0x6447,
    0x5424,
    0x4405,
    0xA7DB,
    0xB7FA,
    0x8799,
    0x97B8,
    0xE75F,
    0xF77E,
    0xC71D,
    0xD73C,
    0x26D3,
    0x36F2,
    0x0691,
    0x16B0,
    0x6657,
    0x7676,
    0x4615,
    0x5634,
    0xD94C,
    0xC96D,
    0xF90E,
    0xE92F,
    0x99C8,
    0x89E9,
    0xB98A,
    0xA9AB,
    0x5844,
    0x4865,
    0x7806,
    0x6827,
    0x18C0,
    0x08E1,
    0x3882,
    0x28A3,
    0xCB7D,
    0xDB5C,
    0xEB3F,
    0xFB1E,
    0x8BF9,
    0x9BD8,
    0xABBB,
    0xBB9A,
    0x4A75,
    0x5A54,
    0x6A37,
    0x7A16,
    0x0AF1,
    0x1AD0,
    0x2AB3,
    0x3A92,
    0xFD2E,
    0xED0F,
    0xDD6C,
    0xCD4D,
    0xBDAA,
    0xAD8B,
    0x9DE8,
    0x8DC9,
    0x7C26,
    0x6C07,
    0x5C64,
    0x4C45,
    0x3CA2,
    0x2C83,
    0x1CE0,
    0x0CC1,
    0xEF1F,
    0xFF3E,
    0xCF5D,
    0xDF7C,
    0xAF9B,
    0xBFBA,
    0x8FD9,
    0x9FF8,
    0x6E17,
    0x7E36,
    0x4E55,
    0x5E74,
    0x2E93,
    0x3EB2,
    0x0ED1,
    0x1EF0,
]


def _crc16(s: str) -> int:
    crc = 0xFFFF
    for c in s:
        j = (ord(c) ^ (crc >> 8)) & 0xFF
        crc = _CRC_TABLE[j] ^ (crc << 8)
    return crc & 0xFFFF


def _tlv_len(s: str) -> str:
    n = len(s)
    return f"0{n}" if n < 10 else str(n)


def build_bank_qr_payload(
    bank_bin: str,
    bank_account_number: str,
    amount: int,
    transfer_content: str,
    bank_account_name: str | None = None,
) -> str:
    """Build VietQR EMV string for bank transfer QR codes.

    Returns an EMV string (not a URL) that the frontend renders as a QR image locally.
    """
    if amount <= 0:
        raise ValueError("Amount must be greater than 0")

    # Beneficiary (bank BIN + account number)
    acq = f"00{_tlv_len(bank_bin)}{bank_bin}"
    con = f"01{_tlv_len(bank_account_number)}{bank_account_number}"
    beneficiary = f"{acq}{con}"
    info = f"0010A00000072701{_tlv_len(beneficiary)}{beneficiary}0208QRIBFTTA"
    consumer_account = f"38{_tlv_len(info)}{info}"

    # Additional data (transfer content)
    add = f"08{_tlv_len(transfer_content)}{transfer_content}"
    additional = f"62{_tlv_len(add)}{add}"

    payload = (
        f"000201"  # Payload Format Indicator
        f"010212"  # Point of Initiation Method (dynamic)
        f"{consumer_account}"
        f"5303704"  # Transaction Currency (VND)
        f"54{_tlv_len(str(amount))}{amount}"
        f"5802VN"  # Country Code
        f"{additional}"
        "6304"  # CRC placeholder
    )
    crc = format(_crc16(payload), "04X")
    return f"{payload}{crc}"
