"""Telegram bot message handlers."""
import uuid
from datetime import datetime, timezone
from typing import Any

from telegram import Update
from telegram.ext import ContextTypes

from app.agent.factory import create_agent
from app.agent.session import get_or_create_session, save_message
from app.telegram_bot.auth import get_linked_member


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command.

    Args:
        update: Telegram update
        context: Bot context
    """
    if not update.message or not update.effective_user:
        return

    # Get linked member
    from app.database import get_db

    async for db in get_db():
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
                "3. Quét mã QR hoặc nhập mã liên kết\n\n"
                "Sau khi liên kết, bạn có thể chat với tôi!"
            )

        await update.message.reply_text(welcome_msg)
        break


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
        session = await get_or_create_session(
            db=db,
            tenant_id=str(member.get("tenant_id", uuid.uuid4())),
            member_id=str(member.get("id", uuid.uuid4())),
            channel="telegram",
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

        # Create agent and run
        agent = await create_agent(
            session_id=str(session.id),
            tenant_id=str(member.get("tenant_id", uuid.uuid4())),
            member_id=str(member.get("id", uuid.uuid4())),
            db=db,
        )

        # Get response from agent
        response = await agent.run(user_text)

        # Save assistant response
        await save_message(
            db,
            session,
            {
                "role": "assistant",
                "content": response,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Send response
        await update.message.reply_text(response)

        break
