"""Telegram-specific agent tooling.

The generic agent factory stays transport-agnostic: it builds the model,
the MCP tools and the hooks, and knows nothing about Telegram. The
Telegram tools — letting the model post back into the chat the request
came from — are assembled here and passed in.

The import is written as ``from agno.tools import telegram as
telegram_tools`` rather than ``from agno.tools.telegram import
TelegramTools`` on purpose: the deep path's last segment (``telegram``)
collides with this repo's own ``routers/telegram.py``, and import
resolvers that match on the trailing path segment then wire the
third-party package to the local router — a phantom dependency that
shows up as a cycle in static analysis.
"""

from agno.tools import telegram as telegram_tools

from courtpay_agents.config import settings
from courtpay_agents.tools.telegram_qr import TelegramQRTools


def build_telegram_tools(telegram_chat_id: str | None) -> list:
    """Build the Telegram tool set for a Telegram-sourced request.

    Returns an empty list when the request did not come from Telegram or
    no bot token is configured — the agent then runs with MCP tools only.
    """
    if not telegram_chat_id or not settings.TELEGRAM_BOT_TOKEN:
        return []

    return [
        telegram_tools.TelegramTools(
            token=settings.TELEGRAM_BOT_TOKEN,
            chat_id=telegram_chat_id,
            enable_send_message=True,
            enable_send_photo=True,
        ),
        TelegramQRTools(
            chat_id=telegram_chat_id,
            token=settings.TELEGRAM_BOT_TOKEN,
        ),
    ]
