"""The Telegram inline-button callback handlers.

The buttons the command handlers render: switch tenant, switch session,
create a session, delete a session.
"""

from telegram import Update
from telegram.ext import ContextTypes
import uuid

from courtpay_agents.telegram_bot.dependencies import deps

def _callback_target(data: str) -> tuple[str, str | None]:
    """The handler a callback's data names, and the argument it carries."""
    for prefix, target in (
        ("switch_tenant:", "switch_tenant"),
        ("switch_session:", "switch_session"),
        ("delete_session:", "delete_session"),
    ):
        if data.startswith(prefix):
            return target, data.split(":")[1]
    if data in ("new_session", "cancel"):
        return data, None
    return "", None


def _callback_handler(target: str):
    """The handler that owns a callback target."""
    return {
        "switch_tenant": _handle_switch_tenant,
        "switch_session": _handle_switch_session,
        "new_session": _handle_new_session_callback,
        "delete_session": _handle_delete_session_confirm,
    }.get(target)


async def _dispatch_callback(query, data: str) -> None:
    """Route a callback's data to the handler that owns it."""
    target, argument = _callback_target(data)
    handler = _callback_handler(target)
    if handler is not None:
        if argument is None:
            await handler(query)
        else:
            await handler(query, argument)
    elif target == "cancel":
        await query.edit_message_text("Đã hủy.")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard callbacks."""
    query = update.callback_query
    await query.answer()

    await _dispatch_callback(query, query.data)

async def _handle_switch_tenant(query, tenant_id_str: str) -> None:
    """Switch active tenant via callback."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        link = member["link"]
        tenant_id = uuid.UUID(tenant_id_str)

        tenants = await deps.get_user_tenants(db, query.from_user.id)
        if not any(t["tenant_id"] == tenant_id for t in tenants):
            await query.edit_message_text("❌ Bạn không thuộc nhóm này.")
            break

        await deps.set_active_tenant(db, link, tenant_id)
        await db.commit()

        tenant_name = next(
            (t["tenant_name"] for t in tenants if t["tenant_id"] == tenant_id),
            tenant_id_str[:8],
        )

        await query.edit_message_text(f"✅ Đã chuyển sang nhóm: {tenant_name}")
        break

async def _handle_switch_session(query, session_id_str: str) -> None:
    """Switch active session via callback."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        link = member["link"]
        await deps.set_active_session(db, link, uuid.UUID(session_id_str))
        await db.commit()

        await query.edit_message_text("✅ Đã chuyển session.")
        break

async def _handle_new_session_callback(query) -> None:
    """Create new session via callback."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        session = await deps.create_new_session(
            db,
            tenant_id=str(member["tenant_id"]),
            member_id=str(member["id"]),
            channel="telegram",
        )

        link = member["link"]
        if link:
            await deps.set_active_session(db, link, session.id)
        await db.commit()

        await query.edit_message_text(f"✅ Tạo session mới: Session {str(session.id)[:8]}")
        break

async def _handle_delete_session_confirm(query, session_id_str: str) -> None:
    """Confirm and execute session deletion via callback."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        member = await deps.get_linked_member(db, query.from_user.id)
        if not member:
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        session_id = uuid.UUID(session_id_str)
        deleted = await deps.delete_session(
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
