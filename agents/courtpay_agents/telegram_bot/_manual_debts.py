"""The debt commands of the Telegram bot.

Reading the pairs that owe each other money and formatting them for the chat.
"""

import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from courtpay_agents.database import get_db
from courtpay_agents.models.tenant_member import TenantMember

from courtpay_agents.telegram_bot._manual_common import (
    _fetch_pairs_for,
    _format_debt_message,
    _is_admin,
    _parse_pick_target_id,
    _reply_text,
    _resolve_callback_member,
    _resolve_caller,
    _resolve_target_member,
)



async def _resolve_debt_target(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    name_query: str,
) -> tuple[TenantMember | None, bool]:
    """Resolve the `/debt @name` target member.

    Returns (target_member, stop). When `stop` is True a reply was already
    sent and the caller must stop processing.
    """
    if not await _is_admin(db, caller_id):
        await _reply_text(update, context,
            "❌ Chỉ admin/owner mới có thể xem công nợ của thành viên khác."
        )
        return None, True
    resolved = await _resolve_target_member(db, tenant_id, name_query, caller_id)
    if resolved is None:
        await _reply_text(update, context,
            f"❌ Không tìm thấy thành viên nào khớp với '{name_query}'."
        )
        return None, True
    if isinstance(resolved, list):
        buttons = [
            [InlineKeyboardButton(
                m.name,
                callback_data=f"debt_pick:{m.id}",
            )]
            for m in resolved
        ]
        await _reply_text(update, context,
            f"Có {len(resolved)} thành viên khớp với '{name_query}'. Chọn một:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return None, True
    return resolved, False

async def _resolve_optional_debt_target(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    name_query: str | None,
) -> tuple[TenantMember | None, bool]:
    """Resolve the `/debt @name` target, if a name was given.

    Returns (target_member, stop).
    """
    if not name_query:
        return None, False
    return await _resolve_debt_target(
        db, update, context, tenant_id, caller_id, name_query
    )

async def _handle_debt_for_db(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    name_query: str | None,
) -> None:
    """Reply with the debt pairs of the caller (or the requested member)."""
    member_info, stop = await _resolve_caller(db, update, context)
    if stop:
        return

    tenant_id = uuid.UUID(str(member_info["tenant_id"]))
    caller_id = uuid.UUID(str(member_info["id"]))
    caller_name = member_info["member_name"]

    target_member, stop = await _resolve_optional_debt_target(
        db, update, context, tenant_id, caller_id, name_query
    )
    if stop:
        return

    target_id = target_member.id if target_member else caller_id
    target_name = target_member.name if target_member else caller_name

    owed, owed_by = await _fetch_pairs_for(db, tenant_id, target_id)
    text = _format_debt_message(target_name, owed, owed_by)
    await _reply_text(update, context, text, parse_mode=ParseMode.HTML)

async def handle_debt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /debt [name] — list debt pairs in both directions.

    Without args: shows caller's own debt pairs.
    With `@name`: admin/owner only; shows that member's debt pairs. If the
    name matches more than one member, an inline keyboard lets the user pick.
    """
    if not update.message or not update.effective_user:
        return

    name_query = " ".join(context.args).lstrip("@").strip() if context.args else None

    async for db in get_db():
        await _handle_debt_for_db(db, update, context, name_query)
        break

async def _resolve_debt_pick_target(
    db: AsyncSession,
    update: Update,
    query,
    target_id: uuid.UUID,
) -> tuple[uuid.UUID, TenantMember] | None:
    """Resolve (tenant_id, target) for a debt pick; None on failure."""
    member_info = await _resolve_callback_member(db, update, query)
    if member_info is None:
        return None

    if not await _is_admin(db, uuid.UUID(str(member_info["id"]))):
        await query.edit_message_text("❌ Chỉ admin/owner mới có thể xem của người khác.")
        return None

    tenant_id = uuid.UUID(str(member_info["tenant_id"]))
    target = await db.get(TenantMember, target_id)
    if not target or target.tenant_id != tenant_id:
        await query.edit_message_text("❌ Không tìm thấy thành viên.")
        return None

    return tenant_id, target

async def _handle_debt_pick(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    query,
    target_id: uuid.UUID,
) -> None:
    """Show the debt pairs of a picked /debt target."""
    resolved = await _resolve_debt_pick_target(db, update, query, target_id)
    if resolved is None:
        return
    tenant_id, target = resolved

    owed, owed_by = await _fetch_pairs_for(db, tenant_id, target_id)
    text = _format_debt_message(target.name, owed, owed_by)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML)

async def handle_debt_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handle inline-keyboard picks for /debt @ambiguousName."""
    query = update.callback_query
    await query.answer()

    target_id = _parse_pick_target_id(query, "debt_pick:")
    if target_id is None:
        return
    if not update.effective_user:
        return

    async for db in get_db():
        await _handle_debt_pick(db, update, context, query, target_id)
        break
