"""Incoming text messages, notices, and bot-mention handling.

What the bot does with a message that is not a command: greet the group,
tell an unlinked user how to link, and hand the text to the agent.
"""

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from courtpay_agents.telegram_bot.agent_helpers import _user_facing_error_text
from courtpay_agents.telegram_bot.dependencies import (
    _has_bot_mention,
    _is_group_chat,
    _is_reply_to_bot,
    _resolve_bot_username,
    _strip_bot_mention,
    deps,
)
import logging

logger = logging.getLogger("courtpay_agents.telegram_bot.handlers")






def _bot_was_added_to_chat(update: Update, bot_username: str | None) -> bool:
    """True when the bot itself is among the newly added chat members."""
    if update.message.new_chat_members:
        for m in update.message.new_chat_members:
            if m.username == bot_username:
                return True
    return False

async def _send_group_greeting(update: Update, bot_username: str | None) -> None:
    """Greet a group the bot has just been added to."""
    bot_username_or_default = bot_username or "bot"
    await update.message.reply_text(
        "👋 Xin chào cả nhóm! Tôi là <b>CourtPay</b> - Trợ lý quản lý chi phí chung.\n\n"
        "Tôi có thể giúp nhóm tự động quản lý thành viên, theo dõi chi tiêu ăn uống, dã ngoại, liên hoan, thể thao (bao gồm cầu lông), du lịch, và tính toán số tiền đóng/nợ của mỗi người một cách minh bạch.\n\n"
        "💡 <b>Cách sử dụng trong nhóm:</b>\n"
        f"• Tag tôi kèm yêu cầu của bạn (Ví dụ: <code>@{bot_username_or_default} kiểm tra số dư</code>)\n"
        "• Trả lời (Reply) trực tiếp tin nhắn của tôi để chat tiếp.\n\n"
        f"⚠️ <b>Lưu ý:</b> Để tôi có thể nhận diện và lưu lịch sử, các thành viên vui lòng nhấn vào tên tôi @{bot_username_or_default} để chat riêng và gửi lệnh <code>/start</code> để liên kết tài khoản của mình trước nhé!",
        parse_mode=ParseMode.HTML,
    )

async def _send_unregistered_notice(
    update: Update, chat, bot_username: str | None
) -> None:
    """Tell an unregistered user how to link their Telegram account."""
    bot_username_or_default = bot_username or "bot"
    if _is_group_chat(chat):
        await update.message.reply_text(
            "❌ Tài khoản của bạn chưa được liên kết với hệ thống.\n"
            f"Vui lòng chat riêng với tôi qua @{bot_username_or_default} và gửi lệnh /start để liên kết tài khoản.",
        )
    else:
        await update.message.reply_text(
            "👋 Xin chào! Tôi là trợ lý quản lý chi phí chung của nhóm.\n\n"
            "Để sử dụng bot, bạn cần liên kết tài khoản Telegram:\n\n"
            f"1️⃣ Truy cập trang web {deps.settings.WEB_URL}\n"
            f"    - Nếu bạn chưa có tài khoản, đăng ký tài khoản tại {deps.settings.WEB_URL}/login\n"
            "2️⃣ Vào phần **Cài đặt** → **Kết nối Telegram**\n"
            "3️⃣ Nhấn nút **Kết nối Telegram**\n\n"
            "Sau khi liên kết, bạn có thể chat với tôi để:\n"
            "• 💰 Kiểm tra số dư\n"
            "• 📝 Tạo chi phí mới\n"
            "• 💸 Ghi nhận chuyển tiền\n"
            "• 📊 Xem báo cáo tổng kết\n\n"
            f"Hoặc dùng /start để bắt đầu liên kết.",
            parse_mode=ParseMode.MARKDOWN,
        )

async def _send_non_text_notice(update: Update) -> None:
    """Tell a registered user that only text messages are supported."""
    await update.message.reply_text(
        "📝 Hiện tại tôi chỉ hỗ trợ tin nhắn văn bản.\n"
        "Vui lòng gửi tin nhắn bằng chữ để tôi có thể hỗ trợ bạn.",
    )

def _mentions_bot(update: Update, bot_username: str | None) -> bool:
    """Whether the message mentions the bot or replies to it."""
    message_text = (update.message.text or update.message.caption or "")
    has_mention = _has_bot_mention(message_text, bot_username)
    is_reply_to_bot = _is_reply_to_bot(update, bot_username)
    return has_mention or is_reply_to_bot


async def _should_answer_in_group(update: Update, chat, bot_username: str | None) -> bool:
    """Whether the bot should answer this message in a group.

    The bot answers when it was just added to the group (it greets), or when
    the message mentions it or replies to it.
    """
    if not _is_group_chat(chat):
        return True

    # Check if the bot itself was added to the group
    if _bot_was_added_to_chat(update, bot_username):
        await _send_group_greeting(update, bot_username)
        return False

    return _mentions_bot(update, bot_username)


async def handle_unregistered_or_non_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle messages from unregistered users or non-text messages (photos, voice, stickers, etc.).

    This handler catches all non-command messages that are NOT plain text.
    For text messages from unregistered users, handle_text_message already replies.

    Args:
        update: Telegram update
        context: Bot context
    """
    if not update.message or not update.effective_user:
        return

    chat = update.effective_chat
    bot_username = await _resolve_bot_username(context)

    # In groups/channels, only respond if the bot is mentioned, replied to, or has been added to the group
    if not await _should_answer_in_group(update, chat, bot_username):
        return

    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, update.effective_user.id)

        if not member:
            # Unregistered user — send friendly onboarding message
            await _send_unregistered_notice(update, chat, bot_username)
        else:
            # Registered user sent a non-text message (photo, sticker, voice, etc.)
            await _send_non_text_notice(update)
        break

def _text_for_group(update: Update, bot_username: str | None, user_text: str) -> str | None:
    """The text for a message sent to a group, or None when the bot ignores it."""
    has_mention = _has_bot_mention(user_text, bot_username)
    is_reply_to_bot = _is_reply_to_bot(update, bot_username)

    if not has_mention and not is_reply_to_bot:
        return None

    # Strip the mention from the text if present (case-insensitive)
    if has_mention and bot_username:
        user_text = _strip_bot_mention(user_text, bot_username)
    return user_text


def _text_for_agent(
    update: Update, chat, bot_username: str | None, user_text: str
) -> str | None:
    """Resolve the text to send to the agent.

    Returns None when the bot should ignore the message (group without
    mention / reply).
    """
    if not _is_group_chat(chat):
        return user_text

    return _text_for_group(update, bot_username, user_text)

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text messages from users.

    Uses a per-user lock to prevent concurrent processing — if a message arrives
    while a previous one is being handled, the user gets a "please wait" notice.
    DB sessions are scoped tightly to avoid holding connections during the long
    agent.arun() streaming call.

    Args:
        update: Telegram update
        context: Bot context
    """
    if not update.message or not update.effective_user or not update.message.text:
        return

    user_text = update.message.text
    chat = update.effective_chat
    bot_username = await _resolve_bot_username(context)

    # Check if we should respond
    user_text = _text_for_agent(update, chat, bot_username, user_text)
    if user_text is None:
        return

    await _run_text_message(
        update, context, user_text, chat, update.effective_user.id
    )


async def _run_text_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_text: str,
    chat,
    user_id: int,
) -> None:
    """Run the agent for a text message, serializing one user's messages."""
    lock = deps.user_lock(user_id)

    if lock.locked():
        await update.message.reply_text(
            "⏳ Đang xử lý tin nhắn trước đó, vui lòng chờ..."
        )
        return

    async with lock:
        try:
            await deps.process_user_message(update, context, user_text, chat)
        except Exception as e:
            logger.error(
                "Unhandled error in handle_text_message for user %s: %s",
                user_id, e, exc_info=True,
            )
            try:
                await update.message.reply_text(
                    _user_facing_error_text(e),
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                pass
