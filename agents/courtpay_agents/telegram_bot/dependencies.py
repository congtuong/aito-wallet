"""Late-bound access to the shared Telegram handler dependencies.

The Telegram handlers are split across focused modules, but the dependency
names they use (``get_linked_member``, ``append_session_message``, ``settings`` ...) are
still exposed on ``courtpay_agents.telegram_bot.handlers`` because the test
suite patches them there, e.g.::

    patch("courtpay_agents.telegram_bot.handlers.get_linked_member")

Resolving every dependency through :data:`deps` at call time keeps those
patches effective no matter which module the implementation lives in.

The lookup goes through :data:`sys.modules` on purpose. A static
``import courtpay_agents.telegram_bot.handlers`` here would close a cycle:
``handlers`` imports the handler modules to re-export their entry points.
"""

from __future__ import annotations

import importlib
import re
import sys
from types import ModuleType

from telegram import Update
from telegram.ext import ContextTypes


async def _resolve_bot_username(context: ContextTypes.DEFAULT_TYPE) -> str | None:
    """Resolve the bot's own username, falling back to 'bot' on lookup failure."""
    bot_username = context.bot.username
    if not bot_username:
        try:
            bot_info = await context.bot.get_me()
            bot_username = bot_info.username
        except Exception:
            bot_username = "bot"
    return bot_username

def _is_group_chat(chat) -> bool:
    """True when the chat is a group / supergroup / channel."""
    return bool(chat and chat.type in ("group", "supergroup", "channel"))

def _has_bot_mention(text: str, bot_username: str | None) -> bool:
    """True when the given text mentions the bot."""
    return bool(bot_username and f"@{bot_username}".lower() in text.lower())

def _is_reply_to_bot(update: Update, bot_username: str | None) -> bool:
    """True when the message replies to a message written by the bot."""
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        replied_username = update.message.reply_to_message.from_user.username
        if replied_username and replied_username.lower() == bot_username.lower():
            return True
    return False

def _strip_bot_mention(text: str, bot_username: str | None) -> str:
    """Remove a leading @mention of the bot from the text (case-insensitive)."""
    return re.sub(rf"@{re.escape(bot_username)}", "", text, flags=re.IGNORECASE).strip()

_HANDLERS_MODULE = "courtpay_agents.telegram_bot.handlers"


def handlers_module() -> ModuleType:
    """Return the ``handlers`` module, importing it on first use."""
    module = sys.modules.get(_HANDLERS_MODULE)
    if module is None:
        module = importlib.import_module(_HANDLERS_MODULE)
    return module


class _Dependencies:
    """Attribute proxy resolving names on the ``handlers`` module at call time."""

    __slots__ = ()

    def __getattr__(self, name: str):
        return getattr(handlers_module(), name)


deps = _Dependencies()
