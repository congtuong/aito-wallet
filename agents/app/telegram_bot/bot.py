"""Telegram bot initialization and setup."""
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from app.telegram_bot.handlers import (
    handle_start,
    handle_help,
    handle_switch,
    handle_sessions,
    handle_new_session,
    handle_delete_session,
    handle_callback,
    handle_text_message,
)
from app.config import settings


def create_telegram_bot() -> Application | None:
    """Create and configure Telegram bot application.

    Returns:
        Application instance or None if no token configured
    """
    if not settings.TELEGRAM_BOT_TOKEN:
        return None

    # Create application
    application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

    # Register handlers
    application.add_handler(CommandHandler("start", handle_start))
    application.add_handler(CommandHandler("help", handle_help))
    application.add_handler(CommandHandler("switch", handle_switch))
    application.add_handler(CommandHandler("sessions", handle_sessions))
    application.add_handler(CommandHandler("new", handle_new_session))
    application.add_handler(CommandHandler("delete", handle_delete_session))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    return application


async def start_telegram_polling() -> None:
    """Start Telegram bot polling in background.

    This should be called in a background task during app startup.
    """
    application = create_telegram_bot()

    if application:
        await application.initialize()
        await application.start()
        await application.updater.start_polling()
