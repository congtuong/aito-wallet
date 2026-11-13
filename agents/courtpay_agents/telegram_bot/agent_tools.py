"""Telegram-specific agent tooling.

The generic agent factory stays transport-agnostic: it builds the model,
the MCP tools and the hooks, and knows nothing about Telegram. The
Telegram tools — letting the model post back into the chat the request
came from — are assembled here and passed in.

Both toolkits here send through the running bot application, so the agent
uses the same token, HTTP client and retry behaviour as every other message.
"""

from courtpay_agents.config import settings
from courtpay_agents.tools.telegram_chat import TelegramChatTools
from courtpay_agents.tools.telegram_qr import TelegramQRTools


def build_telegram_tools(telegram_chat_id: str | None) -> list:
    """Build the Telegram tool set for a Telegram-sourced request.

    Returns an empty list when the request did not come from Telegram or
    no bot token is configured — the agent then runs with MCP tools only.
    """
    if not telegram_chat_id or not settings.TELEGRAM_BOT_TOKEN:
        return []

    return [
        TelegramChatTools(chat_id=telegram_chat_id),
        TelegramQRTools(chat_id=telegram_chat_id),
    ]
