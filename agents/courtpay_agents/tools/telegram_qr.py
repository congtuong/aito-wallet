"""Custom Agno Toolkit for sending bank QR photos via Telegram."""

import json
from io import BytesIO

import qrcode
from agno.tools import Toolkit
from telegram.error import TelegramError


class TelegramQRTools(Toolkit):
    """Sends bank transfer QR photos through the bot's own application.

    The bot already owns one HTTP client and one token; opening a second
    (pyTelegramBotAPI) client here meant two connections and two retry models
    for the same chat.
    """

    def __init__(self, chat_id: str) -> None:
        self.chat_id = chat_id
        super().__init__(name="telegram_qr", tools=[self.send_bank_qr])

    async def send_bank_qr(
        self,
        emv_payload: str,
        bank_name: str,
        account_number: str,
        account_name: str,
        amount: str,
        transfer_content: str,
    ) -> str:
        """Send a bank transfer QR code photo to the Telegram chat.

        Call this AFTER ``generate_bank_transfer_qr`` to send the QR image.
        The user scans this QR with their banking app to make the transfer.

        Args:
            emv_payload: The EMV QR string (``qr_payload``).
            bank_name: Bank short name (e.g. "MBBank").
            account_number: Bank account number.
            account_name: Name of the account holder.
            amount: Transfer amount in VND (e.g. "120000").
            transfer_content: Transfer reference/content string.

        Returns:
            JSON string with status and message_id.
        """
        from courtpay_agents.telegram_bot.bot import get_telegram_application

        application = get_telegram_application()
        if application is None:
            return json.dumps(
                {"status": "error", "message": "Telegram bot is not running"}
            )

        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(emv_payload)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")

            buf = BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)

            try:
                amount_display = f"{int(amount):,}"
            except (ValueError, TypeError):
                amount_display = amount

            caption = (
                f"\U0001f4b8 Th\u00f4ng tin chuy\u1ec3n kho\u1ea3n\n\n"
                f"\U0001f464 Ch\u1ee7 t\u00e0i kho\u1ea3n: {account_name}\n"
                f"\U0001f3e6 Ng\u00e2n h\u00e0ng: {bank_name}\n"
                f"\U0001f522 S\u1ed1 t\u00e0i kho\u1ea3n: {account_number}\n"
                f"\U0001f4b0 S\u1ed1 ti\u1ec1n: {amount_display} VND\n"
                f"\U0001f4dd N\u1ed9i dung: {transfer_content}\n\n"
                f"Qu\u00e9t m\u00e3 QR \u0111\u1ec3 thanh to\u00e1n nhanh h\u01a1n."
            )

            result = await application.bot.send_photo(
                chat_id=self.chat_id, photo=buf, caption=caption
            )
            return json.dumps(
                {"status": "success", "message_id": str(result.message_id)}
            )
        except TelegramError as e:
            return json.dumps({"status": "error", "message": str(e)})
        except Exception as e:  # noqa: BLE001 — a tool must never raise into the model
            return json.dumps({"status": "error", "message": str(e)})
