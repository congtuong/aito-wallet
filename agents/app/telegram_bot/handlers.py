import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

import secrets
from telegram import Update, Message as TelegramMessage, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from agno.run.agent import RunEvent
from app.agent.factory import create_agent
from app.agent.session import get_or_create_session, save_message
from app.agent.agui.utils import extract_response_chunk_content
from app.telegram_bot.auth import get_linked_member, get_user_tenants, set_active_tenant, set_active_session
from app.agent.session import create_new_session, delete_session, get_sessions_for_member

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
        deleted = await delete_session(db, session_id)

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

        if member.get("requires_tenant_switch"):
            await update.message.reply_text(
                "⚠️ Bạn thuộc nhiều nhóm. Vui lòng dùng /switch để chọn nhóm trước khi chat."
            )
            break

        # Get or create session
        # Group chats use shared session; DMs use per-tenant active session
        if chat and chat.type in ["group", "supergroup", "channel"]:
            session_id = f"tg_{chat.id}"
        else:
            link = member.get("link")
            active_session_id = str(link.active_session_id) if link and link.active_session_id else None
            session_id = active_session_id

        if session_id:
            session = await get_or_create_session(
                db=db,
                tenant_id=str(member.get("tenant_id", uuid.uuid4())),
                member_id=str(member.get("id", uuid.uuid4())),
                channel="telegram",
                session_id=session_id,
            )
        else:
            session = await get_or_create_session(
                db=db,
                tenant_id=str(member.get("tenant_id", uuid.uuid4())),
                member_id=str(member.get("id", uuid.uuid4())),
                channel="telegram",
            )
            # Auto-set as active session
            link = member.get("link")
            if link:
                link.active_session_id = session.id
                await db.flush()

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

        break
