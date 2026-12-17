"""Telegram-specific agent tooling.

The generic agent factory stays transport-agnostic: it builds the model,
the MCP tools and the hooks, and knows nothing about Telegram. The
Telegram chat toolkit — letting the model post back into the chat the
request came from — is assembled here and passed in.

QR photos are delivered by the Telegram transport itself from the MCP
settlement/transfer tool results, so the model must not get a second QR
sender that can duplicate the photo and caption.
"""

from courtpay_agents.config import settings
from courtpay_agents.tools.telegram_chat import TelegramChatTools


def build_telegram_tools(telegram_chat_id: str | None) -> list:
    """Build the Telegram tool set for a Telegram-sourced request.

    Returns an empty list when the request did not come from Telegram or
    no bot token is configured — the agent then runs with MCP tools only.
    """
    if not telegram_chat_id or not settings.TELEGRAM_BOT_TOKEN:
        return []

    return [TelegramChatTools(chat_id=telegram_chat_id)]
