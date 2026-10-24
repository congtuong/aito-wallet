"""The manual commands of the Telegram bot.

The implementation is split by concern:

- ``_manual_debts`` — reading and formatting the pairs that owe each other money
- ``_manual_settle`` — settling a pair or a batch
- ``_manual_replies`` — sending text and photos back to the chat

This module wires the commands into the bot.
"""


from courtpay_agents.telegram_bot._manual_debts import handle_debt, handle_debt_callback
from courtpay_agents.telegram_bot._manual_replies import handle_balance
from courtpay_agents.telegram_bot._manual_settle import handle_settle, handle_settle_callback

def register(application) -> None:
    """Wire /balance, /debt, /settle command handlers + their callbacks.

    Safe fallback path when the LLM agent budget is exhausted.
    """
    from telegram.ext import CommandHandler, CallbackQueryHandler

    application.add_handler(CommandHandler("balance", handle_balance))
    application.add_handler(CommandHandler("debt", handle_debt))
    application.add_handler(CommandHandler("settle", handle_settle))
    application.add_handler(CallbackQueryHandler(handle_settle_callback, pattern=r"^settle:"))
    application.add_handler(CallbackQueryHandler(handle_debt_callback, pattern=r"^debt_pick:"))
