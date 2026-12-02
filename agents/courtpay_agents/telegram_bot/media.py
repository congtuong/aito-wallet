"""Photo and image handling for the Telegram bot.

The photo path of the bot: infer the MIME type, download the file, build the
caption, and hand the images to the agent.
"""

from agno.media import Image
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
import mimetypes

from courtpay_agents.telegram_bot.agent_helpers import _user_facing_error_text
from courtpay_agents.telegram_bot.dependencies import deps
from courtpay_agents.telegram_bot.dependencies import (
    _has_bot_mention,
    _is_group_chat,
    _is_reply_to_bot,
    _resolve_bot_username,
    _strip_bot_mention,
)
import logging
from telegram import Message as TelegramMessage

logger = logging.getLogger("courtpay_agents.telegram_bot.handlers")

def _infer_image_mime_type(file_path: str | None) -> str:
    """Infer image MIME type from Telegram file path."""
    if not file_path:
        return "image/jpeg"

    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type and mime_type.startswith("image/"):
        return mime_type
    return "image/jpeg"

async def _download_telegram_photo_as_image(message: TelegramMessage) -> Image:
    """Download the largest Telegram photo and map it to Agno Image."""
    largest_photo = message.photo[-1]
    telegram_file = await largest_photo.get_file()
    image_data = await telegram_file.download_as_bytearray()
    mime_type = _infer_image_mime_type(getattr(telegram_file, "file_path", None))
    return Image(content=bytes(image_data), mime_type=mime_type)

def _strip_photo_mention(caption: str, bot_username: str | None) -> str:
    """The caption without the bot's mention."""
    if caption and bot_username:
        return _strip_bot_mention(caption, bot_username)
    return caption


def _photo_caption_for_agent(
    update: Update, chat, bot_username: str | None, caption: str
) -> str | None:
    """Resolve the caption to send to the agent for a photo message.

    Returns None when the bot should ignore the message (group without
    mention / reply).
    """
    if not _is_group_chat(chat):
        return caption

    has_mention = _has_bot_mention(caption, bot_username)
    is_reply_to_bot = _is_reply_to_bot(update, bot_username)

    if not has_mention and not is_reply_to_bot:
        return None

    # Strip the mention from the caption if present (case-insensitive)
    if has_mention:
        return _strip_photo_mention(caption, bot_username)
    return caption

async def _download_photo_images(message: TelegramMessage) -> list[Image] | None:
    """Download the photo into an Agno Image list, or None on failure."""
    try:
        image = await _download_telegram_photo_as_image(message)
        return [image]
    except Exception as e:
        logger.error("Failed to download Telegram photo: %s", e, exc_info=True)
        await message.reply_text("❌ Không thể tải ảnh. Vui lòng thử gửi lại ảnh rõ hơn.")
        return None

async def _run_photo_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    message: TelegramMessage,
    chat,
    user_text: str,
    images: list[Image],
    user_id: int,
) -> None:
    """Run the agent for a photo, serializing one user's messages."""
    lock = deps.user_lock(user_id)

    if lock.locked():
        await message.reply_text("⏳ Đang xử lý tin nhắn trước đó, vui lòng chờ...")
        return

    async with lock:
        try:
            await deps.process_user_message(update, context, user_text, chat, images=images)
        except Exception as e:
            logger.error(
                "Unhandled error in handle_photo_message for user %s: %s",
                user_id,
                e,
                exc_info=True,
            )
            try:
                await message.reply_text(
                    _user_facing_error_text(
                        e, "❌ Có lỗi xảy ra khi xử lý ảnh, vui lòng thử lại."
                    ),
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                pass


async def _photo_payload(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> tuple[str, list[Image]] | None:
    """The agent's text and images for this photo, or None when there is nothing to do."""
    message = update.message
    chat = update.effective_chat
    bot_username = await _resolve_bot_username(context)
    caption = (message.caption or "").strip()

    caption = _photo_caption_for_agent(update, chat, bot_username, caption)
    if caption is None:
        return None

    user_text = caption or "Hãy phân tích ảnh này và hỗ trợ tôi dựa trên nội dung trong ảnh."

    images = await _download_photo_images(message)
    if images is None:
        return None

    return user_text, images


async def handle_photo_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle photo messages and pass image + caption to the agent."""
    if not update.message or not update.effective_user or not update.message.photo:
        return

    payload = await _photo_payload(update, context)
    if payload is None:
        return
    user_text, images = payload

    await _run_photo_message(
        update,
        context,
        update.message,
        update.effective_chat,
        user_text,
        images,
        update.effective_user.id,
    )
