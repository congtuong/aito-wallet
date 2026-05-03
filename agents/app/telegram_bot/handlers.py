import json
import logging
import uuid
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Dict, List

import secrets
from telegram import Update, Message as TelegramMessage
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from agno.run.agent import RunEvent
from app.agent.factory import create_agent
from app.agent.session import get_or_create_session, save_message
from app.agent.agui.utils import extract_response_chunk_content
from app.telegram_bot.auth import get_linked_member

logger = logging.getLogger(__name__)


class ToolCallTracker:
    """Tracks and formats tool calls for Telegram feedback."""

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
            return "🤔 *Đang suy nghĩ...*"

        text = "🛠 **TIẾN TRÌNH XỬ LÝ**\n\n"
        for call_id in self.order:
            call = self.tool_calls[call_id]
            if call["status"] == "running":
                text += f"⏳ **Đang gọi:** `{call['name']}`\n"
                try:
                    args_str = json.dumps(call["args"], ensure_ascii=False)
                    if len(args_str) < 100:
                        text += f"   └ 📥 `{args_str}`\n"
                except Exception:
                    pass
            else:
                text += f"✅ **Hoàn thành:** `{call['name']}`\n"
                if call["result"] is not None:
                    res_str = str(call["result"])
                    if len(res_str) > 200:
                        res_str = res_str[:197] + "..."
                    text += f"   └ 📤 `{res_str}`\n"
            text += "\n"
        return text.strip()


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
                pass

            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action=ChatAction.TYPING
            )

        # Initial status message
        status_msg = await update.message.reply_text(
            "🤔 *Đang suy nghĩ...*",
            parse_mode=ParseMode.MARKDOWN
        )

        tracker = ToolCallTracker()
        full_response = ""
        last_tracker_text = ""

        try:
            # Get response from agent with streaming to capture tool calls
            async for chunk in agent.arun(user_text, stream=True):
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
                                await status_msg.edit_text(current_text, parse_mode=ParseMode.MARKDOWN)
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
                                await status_msg.edit_text(current_text, parse_mode=ParseMode.MARKDOWN)
                                last_tracker_text = current_text
                            except Exception:
                                pass

                        # Handle special tool results (like QR codes)
                        if tool_call.tool_name == "generate_bank_transfer_qr":
                            result = tool_call.result
                            if result and result.get("success") and "data" in result:
                                d = result["data"]
                                try:
                                    # Use the backend provided QR payload if it's a URL, otherwise construct it
                                    qr_url = d.get("qr_payload")
                                    if not qr_url or not qr_url.startswith("http"):
                                        base_url = f"https://img.vietqr.io/image/{d['bank_bin']}-{d['bank_account_number']}-compact2.png"
                                        params = {
                                            "amount": int(d["amount"]),
                                            "addInfo": d["transfer_content"],
                                            "accountName": d.get("bank_account_name", "")
                                        }
                                        qr_url = f"{base_url}?{urllib.parse.urlencode(params)}"

                                    await update.message.reply_photo(
                                        photo=qr_url,
                                        caption=(
                                            f"💸 **Thông tin chuyển khoản**\n\n"
                                            f"👤 Chủ tài khoản: `{d.get('bank_account_name', 'N/A')}`\n"
                                            f"🏦 Ngân hàng: `{d['bank_bin']}`\n"
                                            f"🔢 Số tài khoản: `{d['bank_account_number']}`\n"
                                            f"💰 Số tiền: `{int(d['amount']):,} VND`\n"
                                            f"📝 Nội dung: `{d['transfer_content']}`\n\n"
                                            f"*Vui lòng quét mã QR để thanh toán nhanh hơn.*"
                                        ),
                                        parse_mode=ParseMode.MARKDOWN
                                    )
                                except Exception as qr_err:
                                    logger.error("Failed to send QR photo: %s", qr_err)

                # Handle text content
                elif chunk.event == RunEvent.run_content:
                    content = extract_response_chunk_content(chunk)
                    if content:
                        full_response += content

        except Exception as e:
            logger.error("Error during agent run: %s", e, exc_info=True)
            await status_msg.edit_text(f"❌ *Có lỗi xảy ra:* {str(e)}", parse_mode=ParseMode.MARKDOWN)
            return

        # Log session state for history debugging
        logger.info(
            "Telegram agent run complete: session_id=%s runs_in_session=%s",
            agent.session_id,
            len(agent._cached_session.runs) if agent._cached_session else "no_cached_session",
        )

        # Save assistant response
        response_text = full_response.strip() or "✅ Đã xử lý xong."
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

        # Update status message to final state
        final_tracker_text = tracker.format_for_telegram()
        if tracker.order:
            await status_msg.edit_text(f"{final_tracker_text}\n\n✅ *Hoàn thành*", parse_mode=ParseMode.MARKDOWN)
        else:
            # If no tools were called, we can just delete the "Thinking" message to keep it clean
            try:
                await status_msg.delete()
            except Exception:
                pass

        # Send final text response
        if full_response:
            await update.message.reply_text(full_response, parse_mode=ParseMode.MARKDOWN)
        elif not tracker.order:
            # Fallback if no content and no tools
            await update.message.reply_text("✅ Đã xử lý yêu cầu của bạn.", parse_mode=ParseMode.MARKDOWN)

        # Update reaction to show completion
        if update.message:
            try:
                await update.message.set_reaction(reaction="👍")
            except Exception:
                pass

        # Update reaction to show completion
        if update.message:
            try:
                await update.message.set_reaction(reaction="👍")
            except Exception:
                pass

        break
