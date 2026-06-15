import asyncio
import html
import json
import logging
import mimetypes
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List

import secrets
from telegram import Update, Message as TelegramMessage, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from agno.exceptions import InputCheckError
from agno.media import Image
from agno.models.message import Message
from agno.run.agent import RunEvent
from app.agent.execution.state import clear_persisted_pending_action
from app.agent.factory import create_agent
from app.agent.execution.loop import prepare_chat_run
from app.agent.history import build_agno_messages_from_session
from app.agent.session import get_or_create_session, save_message
from app.agent.agui.utils import extract_response_chunk_content
from app.telegram_bot.auth import get_linked_member, get_user_tenants, set_active_tenant, set_active_session
from app.agent.session import create_new_session, delete_session, get_sessions_for_member
from app.config import settings

logger = logging.getLogger(__name__)

# Per-user lock to prevent concurrent message processing.
# When a user sends a message while a previous one is being processed,
# the new message is rejected with a "please wait" notice.
_user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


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


STREAM_CHUNK_TIMEOUT_SECONDS = settings.AGENT_STREAM_CHUNK_TIMEOUT_SECONDS


def _is_timeout_error(error: Exception) -> bool:
    """Identify timeout failures from local stream guard or downstream client/tool layers."""
    if isinstance(error, TimeoutError | asyncio.TimeoutError):
        return True

    error_text = str(error).lower()
    return "timed out" in error_text or "timeout" in error_text


def _is_recoverable_agent_error(error: Exception) -> bool:
    """Classify explicit MCP/client 4xx failures that should surface as a short retryable error."""
    error_text = str(error).lower()
    recoverable_markers = (
        "http 400",
        "http 404",
        "400 bad request",
        "404 not found",
        "mcp 400",
        "mcp 404",
    )
    return any(marker in error_text for marker in recoverable_markers)


async def _clear_agno_pending_action(session_id: str) -> None:
    """Clear persisted pending action for a failed Telegram run when possible."""
    from app.agent.db import get_agno_db

    await clear_persisted_pending_action(session_id, get_agno_db())


async def _has_retryable_tool_plan(session_id: str) -> bool:
    """Check whether the current session has a retryable_tool_plan pending action."""
    from app.agent.db import get_agno_db

    agno_db = get_agno_db()
    try:
        from agno.db.base import SessionType

        session = await agno_db.get_session(session_id=session_id, session_type=SessionType.AGENT)
        if not session:
            return False
        session_data = getattr(session, "session_data", None) or {}
        if isinstance(session_data, dict):
            state = session_data.get("session_state", {})
            if isinstance(state, dict):
                pending = state.get("execution_state", {}).get("pending_action")
                if isinstance(pending, dict):
                    return pending.get("type") == "retryable_tool_plan"
        return False
    except Exception:
        return False


async def _iterate_agent_stream(agent, messages: list[Message], arun_kwargs: dict[str, Any]):
    """Yield stream chunks with per-chunk timeout so stuck runs release Telegram lock."""
    stream = agent.arun(input=messages, **arun_kwargs)
    try:
        while True:
            try:
                chunk = await asyncio.wait_for(
                    anext(stream),
                    timeout=STREAM_CHUNK_TIMEOUT_SECONDS,
                )
            except StopAsyncIteration:
                break
            yield chunk
    finally:
        aclose = getattr(stream, "aclose", None)
        if callable(aclose):
            try:
                await aclose()
            except Exception as close_error:
                logger.warning("Failed to close timed out agent stream: %s", close_error, exc_info=True)


class ToolCallTracker:
    """Tracks and formats tool calls for Telegram feedback using robust HTML formatting."""

    def __init__(self):
        self.tool_calls: Dict[str, Dict[str, Any]] = {}
        self.order: List[str] = []

    def add_call(self, call_id: str, name: str, args: Any):
        if call_id not in self.tool_calls:
            self.tool_calls[call_id] = {
                "name": name,
                "args": args,
                "result": None,
                "status": "running",
            }
            self.order.append(call_id)

    def add_result(self, call_id: str, result: Any):
        if call_id in self.tool_calls:
            self.tool_calls[call_id]["result"] = result
            self.tool_calls[call_id]["status"] = "completed"

    def format_for_telegram(self) -> str:
        if not self.order:
            return "🤔 <b>Đang suy nghĩ...</b>"

        text = "🛠 <b>TIẾN TRÌNH XỬ LÝ</b>\n\n"
        for call_id in self.order:
            call = self.tool_calls[call_id]
            name_esc = html.escape(call["name"])
            if call["status"] == "running":
                text += f"⏳ <b>Đang gọi:</b> <code>{name_esc}</code>\n"
                try:
                    args_str = json.dumps(call["args"], ensure_ascii=False)
                    if len(args_str) < 100:
                        args_esc = html.escape(args_str)
                        text += f"   └ 📥 <code>{args_esc}</code>\n"
                except Exception:
                    pass
            else:
                is_error = False
                if call["result"] is not None:
                    res_str = str(call["result"]).strip()
                    if res_str.lower().startswith("error") or res_str.lower().startswith("exception"):
                        is_error = True

                if is_error:
                    text += f"❌ <b>Thất bại:</b> <code>{name_esc}</code>\n"
                else:
                    text += f"✅ <b>Thành công:</b> <code>{name_esc}</code>\n"
            text += "\n"
        return text.strip()


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command. Supports token-based linking."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db
    from app.telegram_bot.auth import link_telegram_account, verify_link_token, set_active_tenant

    # Get DB session
    db_gen = get_db()
    db = await anext(db_gen)

    # Check for linking token in start parameter (t.me/bot?start=TOKEN)
    token = context.args[0] if context.args else None

    if token:
        info = await verify_link_token(db, token)
        if info:
            user_id = info["user_id"]
            tenant_id = info["tenant_id"]
            tg_user = update.effective_user

            link = await link_telegram_account(
                db,
                user_id=user_id,
                telegram_chat_id=str(update.effective_chat.id),
                telegram_user_id=str(tg_user.id)
            )
            # Set active tenant from the link token
            await set_active_tenant(db, link, tenant_id)
            await db.commit()

            await update.message.reply_text(
                "✅ Tài khoản đã được liên kết thành công!\n\n"
                "Chào mừng bạn đến với hệ thống quản lý chi phí chung của nhóm. Bạn có thể bắt đầu chat với trợ lý ảo ngay bây giờ."
            )
            return
        else:
            await update.message.reply_text("❌ Mã liên kết không hợp lệ hoặc đã hết hạn. Vui lòng lấy mã mới từ trang cài đặt.")
            return

    # Default logic (check if already linked)
    member = await get_linked_member(db, update.effective_user.id)

    if member:
        # User is linked
        welcome_msg = (
            f"Xin chào {member.get('member_name', 'bạn')}! 👋\n\n"
            "Tôi là trợ lý quản lý chi phí nhóm. Tôi có thể giúp bạn:\n"
            "• Kiểm tra số dư\n"
            "• Tạo chi phí mới (ăn uống, đi chơi, liên hoan, du lịch, thể thao,...)\n"
            "• Ghi nhận chuyển tiền\n"
            "• Báo cáo tổng kết\n\n"
            "Hãy đặt câu hỏi để bắt đầu!"
        )
    else:
        # User not linked
        welcome_msg = (
            "Xin chào! 👋\n\n"
            "Để sử dụng bot, bạn cần liên kết tài khoản Telegram với tài khoản thành viên.\n\n"
            "1. Truy cập trang web\n"
            "2. Vào phần Cài đặt → Kết nối Telegram\n"
            "3. Nhấn nút 'Kết nối Telegram'\n\n"
            "Sau khi liên kết, bạn có thể chat với tôi!"
        )

    await update.message.reply_text(welcome_msg)


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command.

    Args:
        update: Telegram update
        context: Bot context
    """
    if not update.message:
        return

    help_msg = (
        "📊 *Trợ lý Chi Tiêu Nhóm*\n\n"
        "Các câu hỏi ví dụ:\n"
        "• Tôi có bao nhiêu tiền?\n"
        "• Tạo chi tiêu ăn uống 500k\n"
        "• Chuyển 200k cho Tuấn\n"
        "• Báo cáo tháng này\n"
        "• Tôi nợ bao nhiêu?\n\n"
        "• Công nợ giữa các thành viên\n\n"
        "/start - Liên kết tài khoản\n"
        "/help - Hiển thị trợ giúp này\n"
        "/switch - Chuyển đổi nhóm\n"
        "/sessions - Danh sách session\n"
        "/new [tên] - Tạo session mới\n"
        "/delete - Xóa session hiện tại"
    )

    await update.message.reply_text(help_msg, parse_mode="Markdown")


async def handle_switch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /switch command - show inline keyboard to switch active tenant."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text(
                "❌ Tài khoản chưa liên kết. Vui lòng dùng /start để liên kết."
            )
            break

        tenants = await get_user_tenants(db, update.effective_user.id)

        if len(tenants) <= 1:
            await update.message.reply_text("Bạn chỉ thuộc 1 nhóm. Không cần chuyển đổi.")
            break

        active_tenant_id = member.get("tenant_id")
        buttons = []
        for t in tenants:
            prefix = ">> " if str(t["tenant_id"]) == str(active_tenant_id) else "   "
            buttons.append([
                InlineKeyboardButton(
                    f"{prefix}{t['tenant_name']} ({t['role']})",
                    callback_data=f"switch_tenant:{t['tenant_id']}",
                )
            ])

        await update.message.reply_text(
            "Chọn nhóm để chuyển đổi:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        break


async def handle_sessions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /sessions command - list sessions for active tenant."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        sessions = await get_sessions_for_member(
            db, str(member["tenant_id"]), str(member["id"])
        )

        if not sessions:
            await update.message.reply_text(
                "Chưa có session nào. Chat để tạo session mới hoặc dùng /new."
            )
            break

        link = member.get("link")
        active_session_id = link.active_session_id if link else None

        buttons = []
        for s in sessions:
            is_active = s.id == active_session_id
            prefix = ">> " if is_active else ""
            label = s.name or f"Session {str(s.id)[:8]}"
            ts = s.updated_at.strftime("%d/%m %H:%M") if s.updated_at else ""
            msg_count = len(s.messages) if s.messages else 0
            buttons.append([
                InlineKeyboardButton(
                    f"{prefix}{label} ({msg_count} msgs, {ts})",
                    callback_data=f"switch_session:{s.id}",
                )
            ])

        buttons.append([InlineKeyboardButton("+ Session mới", callback_data="new_session")])

        await update.message.reply_text(
            "Các session của bạn:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        break


async def handle_new_session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /new command - create a new named session."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        name = " ".join(context.args) if context.args else None

        session = await create_new_session(
            db,
            tenant_id=str(member["tenant_id"]),
            member_id=str(member["id"]),
            channel="telegram",
            name=name,
        )

        link = member.get("link")
        if link:
            await set_active_session(db, link, session.id)
        await db.commit()

        display_name = name or f"Session {str(session.id)[:8]}"
        await update.message.reply_text(f"Tạo session mới: {display_name}")
        break


async def handle_delete_session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /delete command - delete active session with confirmation."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        link = member.get("link")
        if not link or not link.active_session_id:
            await update.message.reply_text(
                "Không có session nào đang chọn. Dùng /sessions để chọn."
            )
            break

        await update.message.reply_text(
            "Bạn có chắc muốn xóa session này?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "🗑 Xóa", callback_data=f"delete_session:{link.active_session_id}"
                )],
                [InlineKeyboardButton("Hủy", callback_data="cancel")],
            ]),
        )
        break


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard callbacks."""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("switch_tenant:"):
        await _handle_switch_tenant(query, data.split(":")[1])
    elif data.startswith("switch_session:"):
        await _handle_switch_session(query, data.split(":")[1])
    elif data == "new_session":
        await _handle_new_session_callback(query)
    elif data.startswith("delete_session:"):
        await _handle_delete_session_confirm(query, data.split(":")[1])
    elif data == "cancel":
        await query.edit_message_text("Đã hủy.")


async def _handle_switch_tenant(query, tenant_id_str: str) -> None:
    """Switch active tenant via callback."""
    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        link = member["link"]
        tenant_id = uuid.UUID(tenant_id_str)
        await set_active_tenant(db, link, tenant_id)
        await db.commit()

        tenants = await get_user_tenants(db, query.from_user.id)
        tenant_name = next(
            (t["tenant_name"] for t in tenants if t["tenant_id"] == tenant_id),
            tenant_id_str[:8],
        )

        await query.edit_message_text(f"✅ Đã chuyển sang nhóm: {tenant_name}")
        break


async def _handle_switch_session(query, session_id_str: str) -> None:
    """Switch active session via callback."""
    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        link = member["link"]
        await set_active_session(db, link, uuid.UUID(session_id_str))
        await db.commit()

        await query.edit_message_text("✅ Đã chuyển session.")
        break


async def _handle_new_session_callback(query) -> None:
    """Create new session via callback."""
    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        session = await create_new_session(
            db,
            tenant_id=str(member["tenant_id"]),
            member_id=str(member["id"]),
            channel="telegram",
        )

        link = member["link"]
        if link:
            await set_active_session(db, link, session.id)
        await db.commit()

        await query.edit_message_text(f"✅ Tạo session mới: Session {str(session.id)[:8]}")
        break


async def _handle_delete_session_confirm(query, session_id_str: str) -> None:
    """Confirm and execute session deletion via callback."""
    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        session_id = uuid.UUID(session_id_str)
        deleted = await delete_session(
            db,
            session_id,
            tenant_id=str(member["tenant_id"]),
            member_id=str(member["id"]),
        )

        if deleted:
            link = member["link"]
            if link and link.active_session_id == session_id:
                link.active_session_id = None
                await db.flush()
            await db.commit()
            await query.edit_message_text("✅ Đã xóa session.")
        else:
            await query.edit_message_text("❌ Session không tồn tại.")
        break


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
    bot_username = context.bot.username
    if not bot_username:
        try:
            bot_info = await context.bot.get_me()
            bot_username = bot_info.username
        except Exception:
            bot_username = "bot"

    # In groups/channels, only respond if the bot is mentioned, replied to, or has been added to the group
    if chat and chat.type in ["group", "supergroup", "channel"]:
        # Check if the bot itself was added to the group
        is_bot_added = False
        if update.message.new_chat_members:
            for m in update.message.new_chat_members:
                if m.username == bot_username:
                    is_bot_added = True
                    break

        if is_bot_added:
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
            return

        has_mention = False
        message_text = (update.message.text or update.message.caption or "")
        if bot_username and f"@{bot_username}".lower() in message_text.lower():
            has_mention = True

        is_reply_to_bot = False
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            replied_username = update.message.reply_to_message.from_user.username
            if replied_username and replied_username.lower() == bot_username.lower():
                is_reply_to_bot = True

        if not has_mention and not is_reply_to_bot:
            return

    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            # Unregistered user — send friendly onboarding message
            bot_username_or_default = bot_username or "bot"
            if chat and chat.type in ["group", "supergroup", "channel"]:
                await update.message.reply_text(
                    "❌ Tài khoản của bạn chưa được liên kết với hệ thống.\n"
                    f"Vui lòng chat riêng với tôi qua @{bot_username_or_default} và gửi lệnh /start để liên kết tài khoản.",
                )
            else:
                await update.message.reply_text(
                    "👋 Xin chào! Tôi là trợ lý quản lý chi phí chung của nhóm.\n\n"
                    "Để sử dụng bot, bạn cần liên kết tài khoản Telegram:\n\n"
                    f"1️⃣ Truy cập trang web {settings.WEB_URL}\n"
                    f"    - Nếu bạn chưa có tài khoản, đăng ký tài khoản tại {settings.WEB_URL}/login\n"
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
        else:
            # Registered user sent a non-text message (photo, sticker, voice, etc.)
            await update.message.reply_text(
                "📝 Hiện tại tôi chỉ hỗ trợ tin nhắn văn bản.\n"
                "Vui lòng gửi tin nhắn bằng chữ để tôi có thể hỗ trợ bạn.",
            )
        break


async def handle_photo_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle photo messages and pass image + caption to the agent."""
    if not update.message or not update.effective_user or not update.message.photo:
        return

    message = update.message
    chat = update.effective_chat
    bot_username = context.bot.username
    if not bot_username:
        try:
            bot_info = await context.bot.get_me()
            bot_username = bot_info.username
        except Exception:
            bot_username = "bot"
    caption = (message.caption or "").strip()

    if chat and chat.type in ["group", "supergroup", "channel"]:
        has_mention = False
        if bot_username and caption and f"@{bot_username}".lower() in caption.lower():
            has_mention = True

        is_reply_to_bot = False
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            replied_username = update.message.reply_to_message.from_user.username
            if replied_username and replied_username.lower() == bot_username.lower():
                is_reply_to_bot = True

        if not has_mention and not is_reply_to_bot:
            return

        # Strip the mention from the caption if present (case-insensitive)
        if has_mention and caption and bot_username:
            import re
            caption = re.sub(rf"@{re.escape(bot_username)}", "", caption, flags=re.IGNORECASE).strip()

    user_text = caption or "Hãy phân tích ảnh này và hỗ trợ tôi dựa trên nội dung trong ảnh."

    try:
        image = await _download_telegram_photo_as_image(message)
        images = [image]
    except Exception as e:
        logger.error("Failed to download Telegram photo: %s", e, exc_info=True)
        await message.reply_text("❌ Không thể tải ảnh. Vui lòng thử gửi lại ảnh rõ hơn.")
        return

    user_id = update.effective_user.id
    lock = _user_locks[user_id]

    if lock.locked():
        await message.reply_text("⏳ Đang xử lý tin nhắn trước đó, vui lòng chờ...")
        return

    async with lock:
        try:
            await _process_user_message(update, context, user_text, chat, images=images)
        except Exception as e:
            logger.error(
                "Unhandled error in handle_photo_message for user %s: %s",
                user_id,
                e,
                exc_info=True,
            )
            try:
                await message.reply_text(
                    "❌ Có lỗi xảy ra khi xử lý ảnh, vui lòng thử lại.",
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                pass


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
    bot_username = context.bot.username
    if not bot_username:
        try:
            bot_info = await context.bot.get_me()
            bot_username = bot_info.username
        except Exception:
            bot_username = "bot"

    # Check if we should respond
    if chat and chat.type in ["group", "supergroup", "channel"]:
        has_mention = False
        if bot_username and f"@{bot_username}".lower() in user_text.lower():
            has_mention = True

        is_reply_to_bot = False
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            replied_username = update.message.reply_to_message.from_user.username
            if replied_username and replied_username.lower() == bot_username.lower():
                is_reply_to_bot = True

        if not has_mention and not is_reply_to_bot:
            return

        # Strip the mention from the text if present (case-insensitive)
        if has_mention and bot_username:
            import re
            user_text = re.sub(rf"@{re.escape(bot_username)}", "", user_text, flags=re.IGNORECASE).strip()

    # ── Concurrency guard: one message at a time per user ──
    user_id = update.effective_user.id
    lock = _user_locks[user_id]

    if lock.locked():
        await update.message.reply_text(
            "⏳ Đang xử lý tin nhắn trước đó, vui lòng chờ..."
        )
        return

    async with lock:
        try:
            await _process_user_message(update, context, user_text, chat)
        except Exception as e:
            logger.error(
                "Unhandled error in handle_text_message for user %s: %s",
                user_id, e, exc_info=True,
            )
            try:
                await update.message.reply_text(
                    "❌ Có lỗi xảy ra, vui lòng thử lại.",
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                pass


async def _process_user_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_text: str,
    chat,
    images: list[Image] | None = None,
) -> None:
    """Inner logic for processing a text or photo message.

    Separated from handle_text_message so the concurrency lock and top-level
    error handling stay clean.
    """
    from app.database import get_db
    from app.models.agent_session import AgentSession

    # ── Phase 1: DB read — get member, session, save user message ──
    # Short-lived DB session; released before the long agent run.
    member_info: dict | None = None
    agno_session_id: str | None = None
    tenant_id_str: str | None = None
    member_id_str: str | None = None
    chat_id_str = str(chat.id) if chat else str(update.effective_user.id)

    async for db in get_db():
        member_info = await get_linked_member(db, update.effective_user.id)

        if not member_info:
            bot_username = context.bot.username or "bot"
            if chat and chat.type in ["group", "supergroup", "channel"]:
                await update.message.reply_text(
                    "❌ Tài khoản của bạn chưa được liên kết với hệ thống.\n"
                    f"Vui lòng chat riêng với tôi qua @{bot_username} và gửi lệnh /start để liên kết tài khoản."
                )
            else:
                await update.message.reply_text(
                    "❌ Tài khoản chưa liên kết. Vui lòng dùng /start để liên kết."
                )
            return

        if member_info.get("requires_tenant_switch"):
            await update.message.reply_text(
                "⚠️ Bạn thuộc nhiều nhóm. Vui lòng dùng /switch để chọn nhóm trước khi chat."
            )
            return

        tenant_id_str = str(member_info["tenant_id"])
        member_id_str = str(member_info["id"])

        # Get or create session
        # Group chats use a stable shared external key; DMs use per-tenant active session
        external_session_key = None
        if chat and chat.type in ["group", "supergroup", "channel"]:
            session_id = None
            external_session_key = f"telegram_group:{chat.id}"
        else:
            link = member_info.get("link")
            active_session_id = str(link.active_session_id) if link and link.active_session_id else None
            session_id = active_session_id

        session = await get_or_create_session(
            db=db,
            tenant_id=tenant_id_str,
            member_id=member_id_str,
            channel="telegram",
            session_id=session_id,
            external_session_key=external_session_key,
        )
        if not external_session_key and not session_id:
            # Auto-set as active session
            link = member_info.get("link")
            if link:
                link.active_session_id = session.id
                await db.flush()

        agno_session_id = str(session.id)

        # Save user message
        user_content = user_text
        if images:
            user_content = f"{user_text}\n\n[Ảnh đính kèm: {len(images)} ảnh]"

        await save_message(
            db,
            session,
            {
                "role": "user",
                "content": user_content,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await db.commit()
        break  # exit async-for; session is committed

    # Capture message history before session object goes out of scope
    session_messages = session.messages

    # Bail out if member lookup failed
    if not member_info or not agno_session_id:
        return

    # ── Phase 2: Agent run — NO open DB session held ──
    # Create a fresh, short-lived DB session just for agent factory (it may need
    # to resolve API keys), then release it before streaming.
    async for db in get_db():
        agent = await create_agent(
            session_id=agno_session_id,
            tenant_id=tenant_id_str,
            member_id=member_id_str,
            db=db,
            telegram_chat_id=chat_id_str,
        )
        break

    # Build explicit message history from app's session store so Agno DB
    # failures don't erase conversation context.
    agno_messages = build_agno_messages_from_session(session_messages)
    if images and agno_messages and agno_messages[-1].role == "user":
        # Replace annotated text with original text + actual image payload
        agno_messages[-1] = Message(role="user", content=user_text, images=images)

    # Code-enforced task planning: inject active task into messages
    prepared_messages, session_state, _, task_plan = await prepare_chat_run(
        agent=agent,
        session_id=session_id,
        messages=agno_messages,
    )
    arun_kwargs = {"stream": True, "stream_events": True, "session_state": session_state}

    # Pre-check: try to read the Agno session directly to verify DB access
    from app.agent.db import get_agno_db
    agno_db = get_agno_db()
    try:
        from agno.db.base import SessionType
        existing = await agno_db.get_session(
            session_id=agno_session_id, session_type=SessionType.AGENT
        )
        logger.info(
            "Telegram pre-check: agno_session_id=%s existing_in_agno_db=%s",
            agno_session_id,
            "YES" if existing else "NO",
        )
    except Exception as e:
        logger.error("Telegram pre-check FAILED: %s", e)

    # Add reaction and send typing indicator
    if update.message:
        try:
            await update.message.set_reaction(reaction="🤔")
        except Exception:
            pass

        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id,
            action=ChatAction.TYPING
        )

    status_msg: TelegramMessage | None = None

    tracker = ToolCallTracker()
    full_response = ""
    last_tracker_text = ""

    try:
        # Get response from agent with streaming to capture tool calls
        async for chunk in _iterate_agent_stream(agent, prepared_messages, arun_kwargs):
            # Handle tool calls
            if chunk.event == RunEvent.tool_call_started:
                tool_call = chunk.tool
                if tool_call:
                    tracker.add_call(
                        tool_call.tool_call_id,
                        tool_call.tool_name,
                        tool_call.tool_args
                    )
                    current_text = tracker.format_for_telegram()
                    if current_text != last_tracker_text:
                        try:
                            if status_msg is None:
                                status_msg = await update.message.reply_text(
                                    current_text,
                                    parse_mode=ParseMode.HTML,
                                )
                            else:
                                await status_msg.edit_text(current_text, parse_mode=ParseMode.HTML)
                            last_tracker_text = current_text
                        except Exception:
                            pass

            elif chunk.event == RunEvent.tool_call_completed:
                tool_call = chunk.tool
                if tool_call:
                    tracker.add_result(tool_call.tool_call_id, tool_call.result)
                    current_text = tracker.format_for_telegram()
                    if current_text != last_tracker_text:
                        try:
                            if status_msg is None:
                                status_msg = await update.message.reply_text(
                                    current_text,
                                    parse_mode=ParseMode.HTML,
                                )
                            else:
                                await status_msg.edit_text(current_text, parse_mode=ParseMode.HTML)
                            last_tracker_text = current_text
                        except Exception:
                            pass

            # Handle text content
            elif chunk.event == RunEvent.run_content:
                content = extract_response_chunk_content(chunk)
                if content:
                    full_response += content

    except Exception as e:
        logger.error("Error during agent run: %s", e, exc_info=True)
        if isinstance(e, InputCheckError):
            blocked_text = f"❌ {e.message}"
            try:
                if status_msg is not None:
                    await status_msg.edit_text(blocked_text)
                else:
                    await update.message.reply_text(blocked_text)
            except Exception:
                pass
            return
        should_clear_pending_action = _is_recoverable_agent_error(e) or _is_timeout_error(e)
        if agno_session_id and should_clear_pending_action:
            try:
                # Preserve retryable recovery plans so the agent can resume on next turn
                if not await _has_retryable_tool_plan(agno_session_id):
                    await _clear_agno_pending_action(agno_session_id)
            except Exception as cleanup_error:
                logger.warning(
                    "Failed to clear pending action for telegram session %s: %s",
                    agno_session_id,
                    cleanup_error,
                    exc_info=True,
                )
        error_text = "❌ Có lỗi xảy ra khi xử lý yêu cầu. Vui lòng thử lại."
        if _is_timeout_error(e):
            error_text = "❌ Hệ thống xử lý quá lâu. Vui lòng thử lại."
        try:
            if status_msg is not None:
                await status_msg.edit_text(error_text)
            else:
                await update.message.reply_text(error_text)
        except Exception:
            pass
        return

    # Log session state for history debugging
    logger.info(
        "Telegram agent run complete: session_id=%s runs_in_session=%s",
        agent.session_id,
        len(agent._cached_session.runs) if agent._cached_session else "no_cached_session",
    )

    # ── Phase 3: DB write — save assistant response ──
    response_text = full_response.strip() or "✅ Đã xử lý xong."
    async for db in get_db():
        session = await db.get(AgentSession, uuid.UUID(agno_session_id))
        if session:
            await save_message(
                db,
                session,
                {
                    "role": "assistant",
                    "content": response_text,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
        await db.commit()
        break

    # Update status message to final state
    final_tracker_text = tracker.format_for_telegram()
    if tracker.order:
        try:
            completion_text = f"{final_tracker_text}\n\n✅ <b>Hoàn thành</b>"
            if status_msg is not None:
                await status_msg.edit_text(completion_text, parse_mode=ParseMode.HTML)
            else:
                await update.message.reply_text(completion_text, parse_mode=ParseMode.HTML)
        except Exception:
            pass

    # Send final text response
    if full_response:
        await update.message.reply_text(
            full_response,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
    elif not tracker.order:
        # Fallback if no content and no tools
        await update.message.reply_text("✅ Đã xử lý yêu cầu của bạn.", parse_mode=ParseMode.MARKDOWN)

    # Update reaction to show completion
    if update.message:
        try:
            await update.message.set_reaction(reaction="👍")
        except Exception:
            pass
