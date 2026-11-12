"""The Telegram session and tenant commands.

`/start`, `/help`, `/switch`, `/sessions`, `/new` and `/delete`.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatType
from telegram.ext import ContextTypes

from courtpay_agents.telegram_bot.dependencies import deps

async def _link_with_token(update: Update, db, token: str) -> None:
    """Link the Telegram account using a token from the /start parameter."""
    from courtpay_agents.telegram_bot.auth import link_telegram_account, verify_link_token

    info = await verify_link_token(db, token)
    if not info:
        await update.message.reply_text("❌ Mã liên kết không hợp lệ hoặc đã hết hạn. Vui lòng lấy mã mới từ trang cài đặt.")
        return

    # The chat id stored here is where every notification goes. Linking from a
    # group would make one member's debt messages land in front of everybody,
    # so linking only happens in the bot's private chat.
    chat = update.effective_chat
    if chat is None or chat.type != ChatType.PRIVATE:
        await update.message.reply_text(
            "🔒 Để bảo mật, hãy mở chat riêng với bot rồi bấm lại link liên kết. "
            "Thông báo nợ chỉ được gửi vào chat riêng."
        )
        return

    user_id = info["user_id"]
    tenant_id = info["tenant_id"]
    tg_user = update.effective_user

    try:
        link = await link_telegram_account(
            db,
            user_id=user_id,
            telegram_chat_id=str(update.effective_chat.id),
            telegram_user_id=str(tg_user.id),
        )
    except ValueError:
        await update.message.reply_text(
            "❌ Telegram này đã được liên kết với một tài khoản khác."
        )
        return
    # Set active tenant from the link token
    await deps.set_active_tenant(db, link, tenant_id)
    await db.commit()

    await update.message.reply_text(
        "✅ Tài khoản đã được liên kết thành công!\n\n"
        "Chào mừng bạn đến với hệ thống quản lý chi phí chung của nhóm. Bạn có thể bắt đầu chat với trợ lý ảo ngay bây giờ."
    )


def _welcome_message(member) -> str:
    """The greeting for a user who is (or is not) linked."""
    if member:
        # User is linked
        return (
            f"Xin chào {member.get('member_name', 'bạn')}! 👋\n\n"
            "Tôi là trợ lý quản lý chi phí nhóm. Tôi có thể giúp bạn:\n"
            "• Kiểm tra số dư\n"
            "• Tạo chi phí mới (ăn uống, đi chơi, liên hoan, du lịch, thể thao,...)\n"
            "• Ghi nhận chuyển tiền\n"
            "• Báo cáo tổng kết\n\n"
            "Hãy đặt câu hỏi để bắt đầu!"
        )
    # User not linked
    return (
        "Xin chào! 👋\n\n"
        "Để sử dụng bot, bạn cần liên kết tài khoản Telegram với tài khoản thành viên.\n\n"
        "1. Truy cập trang web\n"
        "2. Vào phần Cài đặt → Kết nối Telegram\n"
        "3. Nhấn nút 'Kết nối Telegram'\n\n"
        "Sau khi liên kết, bạn có thể chat với tôi!"
    )


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command. Supports token-based linking."""
    if not update.message or not update.effective_user:
        return

    from courtpay_agents.database import get_db

    # Get DB session
    db_gen = get_db()
    db = await anext(db_gen)

    # Check for linking token in start parameter (t.me/bot?start=TOKEN)
    token = context.args[0] if context.args else None

    if token:
        await _link_with_token(update, db, token)
        return

    # Default logic (check if already linked)
    member = await deps.get_linked_member(db, update.effective_user.id)

    await update.message.reply_text(_welcome_message(member))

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

def _tenant_buttons(tenants, active_tenant_id) -> list[list[InlineKeyboardButton]]:
    """The button for each group, marking the active one."""
    buttons = []
    for t in tenants:
        prefix = ">> " if str(t["tenant_id"]) == str(active_tenant_id) else "   "
        buttons.append([
            InlineKeyboardButton(
                f"{prefix}{t['tenant_name']} ({t['role']})",
                callback_data=f"switch_tenant:{t['tenant_id']}",
            )
        ])
    return buttons


async def handle_switch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /switch command - show inline keyboard to switch active tenant."""
    if not update.message or not update.effective_user:
        return

    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text(
                "❌ Tài khoản chưa liên kết. Vui lòng dùng /start để liên kết."
            )
            break

        tenants = await deps.get_user_tenants(db, update.effective_user.id)

        if len(tenants) <= 1:
            await update.message.reply_text("Bạn chỉ thuộc 1 nhóm. Không cần chuyển đổi.")
            break

        await update.message.reply_text(
            "Chọn nhóm để chuyển đổi:",
            reply_markup=InlineKeyboardMarkup(
                _tenant_buttons(tenants, member.get("tenant_id"))
            ),
        )
        break

def _session_button(session, active_session_id) -> list[InlineKeyboardButton]:
    """The button for one session, marked when it is the active one."""
    is_active = session.id == active_session_id
    prefix = ">> " if is_active else ""
    label = session.name or f"Session {str(session.id)[:8]}"
    ts = session.updated_at.strftime("%d/%m %H:%M") if session.updated_at else ""
    msg_count = len(session.messages) if session.messages else 0
    return [
        InlineKeyboardButton(
            f"{prefix}{label} ({msg_count} msgs, {ts})",
            callback_data=f"switch_session:{session.id}",
        )
    ]


def _session_buttons(sessions, active_session_id) -> list[list[InlineKeyboardButton]]:
    """The session buttons, plus the one that creates a new session."""
    buttons = [_session_button(session, active_session_id) for session in sessions]
    buttons.append([InlineKeyboardButton("+ Session mới", callback_data="new_session")])
    return buttons


async def _list_sessions(update: Update, db, member) -> None:
    """Reply with the member's sessions and the buttons to switch between them."""
    sessions = await deps.get_sessions_for_member(
        db, str(member["tenant_id"]), str(member["id"])
    )

    if not sessions:
        await update.message.reply_text(
            "Chưa có session nào. Chat để tạo session mới hoặc dùng /new."
        )
        return

    link = member.get("link")
    active_session_id = link.active_session_id if link else None

    await update.message.reply_text(
        "Các session của bạn:",
        reply_markup=InlineKeyboardMarkup(_session_buttons(sessions, active_session_id)),
    )


async def handle_sessions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /sessions command - list sessions for active tenant."""
    if not update.message or not update.effective_user:
        return

    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        await _list_sessions(update, db, member)
        break

async def _create_session(update: Update, context: ContextTypes.DEFAULT_TYPE, db, member) -> None:
    """Create a named session and make it the active one."""
    name = " ".join(context.args) if context.args else None

    session = await deps.create_new_session(
        db,
        tenant_id=str(member["tenant_id"]),
        member_id=str(member["id"]),
        channel="telegram",
        name=name,
    )

    link = member.get("link")
    if link:
        await deps.set_active_session(db, link, session.id)
    await db.commit()

    display_name = name or f"Session {str(session.id)[:8]}"
    await update.message.reply_text(f"Tạo session mới: {display_name}")


async def handle_new_session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /new command - create a new named session."""
    if not update.message or not update.effective_user:
        return

    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        await _create_session(update, context, db, member)
        break


def _delete_session_buttons(active_session_id) -> InlineKeyboardMarkup:
    """The confirm/cancel buttons for deleting the active session."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "🗑 Xóa", callback_data=f"delete_session:{active_session_id}"
        )],
        [InlineKeyboardButton("Hủy", callback_data="cancel")],
    ])


async def _confirm_delete_session(update: Update, member) -> None:
    """Ask the member to confirm deleting the active session."""
    link = member.get("link")
    if not link or not link.active_session_id:
        await update.message.reply_text(
            "Không có session nào đang chọn. Dùng /sessions để chọn."
        )
        return

    await update.message.reply_text(
        "Bạn có chắc muốn xóa session này?",
        reply_markup=_delete_session_buttons(link.active_session_id),
    )


async def handle_delete_session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /delete command - delete active session with confirmation."""
    if not update.message or not update.effective_user:
        return

    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, update.effective_user.id)

        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết.")
            break

        await _confirm_delete_session(update, member)
        break
