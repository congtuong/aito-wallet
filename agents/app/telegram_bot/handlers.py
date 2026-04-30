"""Telegram bot message handlers."""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import secrets
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from app.agent.factory import create_agent
from app.agent.session import get_or_create_session, save_message
from app.telegram_bot.auth import get_linked_member

logger = logging.getLogger(__name__)


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command. Supports token-based linking."""
    if not update.message or not update.effective_user:
        return

    from app.database import get_db
    from app.telegram_bot.auth import link_telegram_account, verify_link_token

    # Get DB session
    db_gen = get_db()
    db = await anext(db_gen)

    # Check for linking token in start parameter (t.me/bot?start=TOKEN)
    token = context.args[0] if context.args else None

    if token:
        info = await verify_link_token(db, token)
        if info:
            user_id = info["user_id"]
            tg_user = update.effective_user

            await link_telegram_account(
                db,
                user_id=user_id,
                telegram_chat_id=str(update.effective_chat.id),
                telegram_user_id=str(tg_user.id)
            )
            await update.message.reply_text(
                "✅ Tài khoản đã được liên kết thành công!\n\n"
                "Chào mừng bạn đến với hệ thống quản lý cầu lông. Bạn có thể bắt đầu chat với trợ lý ảo ngay bây giờ."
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
            "Tôi là trợ lý quản lý chi phí cầu lông. Tôi có thể giúp bạn:\n"
            "• Kiểm tra số dư\n"
            "• Tạo chi phí mới\n"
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
        "🏸 *Trợ lý Cầu Lông*\n\n"
        "Các câu hỏi ví dụ:\n"
        "• Tôi có bao nhiêu tiền?\n"
        "• Tạo chi tiêu đặt sân 500k\n"
        "• Chuyển 200k cho Tuấn\n"
        "• Báo cáo tháng này\n"
        "• Tôi nợ bao nhiêu?\n\n"
        "• Công nợ giữa các thành viên\n\n"
        "/start - Liên kết tài khoản\n"
        "/help - Hiển thị trợ giúp này"
    )

    await update.message.reply_text(help_msg, parse_mode="Markdown")


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text messages from users.

    Args:
        update: Telegram update
        context: Bot context
    """
    if not update.message or not update.effective_user or not update.message.text:
        return

    user_text = update.message.text
    chat = update.effective_chat
    bot_username = context.bot.username

    # Check if we should respond
    if chat and chat.type in ["group", "supergroup", "channel"]:
        # In groups/channels, only respond if mentioned
        if f"@{bot_username}" not in user_text:
            return
        # Strip the mention from the text
        user_text = user_text.replace(f"@{bot_username}", "").strip()

    # Get linked member
    from app.database import get_db

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text(
                "❌ Tài khoản chưa liên kết. Vui lòng dùng /start để liên kết."
            )
            break

        # Get or create session
        # Use chat.id as the session identifier for shared context in groups
        session_id = f"tg_{chat.id}" if chat else f"tgu_{update.effective_user.id}"

        session = await get_or_create_session(
            db=db,
            tenant_id=str(member.get("tenant_id", uuid.uuid4())),
            member_id=str(member.get("id", uuid.uuid4())),
            channel="telegram",
            session_id=session_id,
        )

        # Save user message
        await save_message(
            db,
            session,
            {
                "role": "user",
                "content": user_text,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await db.commit()

        # Create agent and run
        agno_session_id = str(session.id)
        agent = await create_agent(
            session_id=agno_session_id,
            tenant_id=str(member.get("tenant_id", uuid.uuid4())),
            member_id=str(member.get("id", uuid.uuid4())),
            db=db,
            telegram_chat_id=str(chat.id) if chat else str(update.effective_user.id),
        )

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
                # Add a "Thinking" reaction to the user's message
                await update.message.set_reaction(reaction="🤔")
            except Exception:
                # Reactions might fail if not supported or not allowed
                pass

            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action=ChatAction.TYPING
            )

        # Get response from agent
        # agent.run returns a RunResponse object, content is in content
        run_response = await agent.arun(user_text)
        response_text = run_response.content if hasattr(run_response, "content") else str(run_response)

        # Log session state for history debugging
        logger.info(
            "Telegram agent run complete: session_id=%s runs_in_session=%s",
            agent.session_id,
            len(agent._cached_session.runs) if agent._cached_session else "no_cached_session",
        )

        # Save assistant response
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

        # Send response
        await update.message.reply_text(response_text, parse_mode=ParseMode.MARKDOWN)

        # Update reaction to show completion
        if update.message:
            try:
                await update.message.set_reaction(reaction="👍")
            except Exception:
                pass

        break
