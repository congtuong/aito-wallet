"""Telegram chat tools backed by the bot's own application.

The model may post back into the chat a request came from. These tools use the
already-running ``Application`` — same token, same HTTP client, same retry
behaviour as every other bot message — instead of opening a second client.
"""

import json
from typing import Optional

from agno.tools import Toolkit
from telegram.error import TelegramError


class TelegramChatTools(Toolkit):
    """``send_message`` / ``send_photo`` for one chat."""

    def __init__(self, chat_id: str) -> None:
        self.chat_id = chat_id
        super().__init__(name="telegram", tools=[self.send_message, self.send_photo])

    @staticmethod
    def _result(message) -> str:
        return json.dumps({"status": "success", "message_id": str(message.message_id)})

    async def send_message(self, message: str) -> str:
        """Send a text message to a Telegram chat.

        Args:
            message: The message text to send.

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
            return self._result(
                await application.bot.send_message(chat_id=self.chat_id, text=message)
            )
        except TelegramError as e:
            return json.dumps({"status": "error", "message": str(e)})

    async def send_photo(self, photo: bytes, caption: Optional[str] = None) -> str:
        """Send a photo to a Telegram chat.

        Args:
            photo: The photo as bytes.
            caption: Optional caption for the photo.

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
            return self._result(
                await application.bot.send_photo(
                    chat_id=self.chat_id, photo=photo, caption=caption
                )
            )
        except TelegramError as e:
            return json.dumps({"status": "error", "message": str(e)})
