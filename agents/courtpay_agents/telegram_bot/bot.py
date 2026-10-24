"""Telegram bot initialization and setup."""
import logging

from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from courtpay_agents.telegram_bot.handlers import (
    handle_start,
    handle_help,
    handle_switch,
    handle_sessions,
    handle_new_session,
    handle_delete_session,
    handle_callback,
    handle_text_message,
    handle_photo_message,
    handle_unregistered_or_non_text,
)
from courtpay_agents.telegram_bot.group_link import handle_link_group
from courtpay_agents.telegram_bot.manual_commands import register as register_manual_commands
from courtpay_agents.telegram_bot.event_commands import register as register_event_commands
from courtpay_agents.config import settings

logger = logging.getLogger(__name__)


async def _error_handler(update, context) -> None:
    """Global error handler — prevents unhandled exceptions from crashing the polling loop."""
    logger.error(
        "Unhandled exception in Telegram handler: %s",
        context.error,
        exc_info=context.error,
    )


# Global reference to initialized bot application
_bot_application: Application | None = None


def get_telegram_application() -> Application | None:
    """Get the active Telegram bot application instance."""
    return _bot_application


def create_telegram_bot() -> Application | None:
    """Create and configure Telegram bot application.

    Returns:
        Application instance or None if no token configured
    """
    global _bot_application
    if not settings.TELEGRAM_BOT_TOKEN:
        return None

    # Create application builder
    builder = Application.builder().token(settings.TELEGRAM_BOT_TOKEN)

    # In webhook mode, we don't need the local updater threads to save resources
    if settings.TELEGRAM_MODE == "webhook":
        builder.updater(None)

    application = builder.build()

    # Register handlers
    application.add_handler(CommandHandler("start", handle_start))
    application.add_handler(CommandHandler("help", handle_help))
    application.add_handler(CommandHandler("switch", handle_switch))
    application.add_handler(CommandHandler("sessions", handle_sessions))
    application.add_handler(CommandHandler("new", handle_new_session))
    application.add_handler(CommandHandler("delete", handle_delete_session))
    application.add_handler(CommandHandler("link_group", handle_link_group))
    application.add_handler(CallbackQueryHandler(handle_callback))

    # Manual commands: /balance, /debt, /settle — bypass LLM agent (P9).
    register_manual_commands(application)
    # Event read commands: /event /events /events_week — direct DB views.
    register_event_commands(application)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    application.add_handler(MessageHandler(filters.PHOTO & ~filters.COMMAND, handle_photo_message))
    # Catch-all for non-text messages (photos, stickers, voice, documents, etc.)
    application.add_handler(MessageHandler(~filters.COMMAND & ~filters.TEXT & ~filters.PHOTO, handle_unregistered_or_non_text))

    # Global error handler — catch-all so unhandled exceptions never crash polling
    application.add_error_handler(_error_handler)

    _bot_application = application
    return application



async def start_telegram_polling() -> None:
    """Start Telegram bot polling in background.

    This should be called in a background task during app startup.
    """
    application = create_telegram_bot()

    if application:
        await application.initialize()
        try:
            bot_info = await application.bot.get_me()
            logger.info("Telegram bot initialized: @%s", bot_info.username)
        except Exception as e:
            logger.error("Failed to fetch Telegram bot info: %s", e)
        await application.start()
        await application.updater.start_polling()
