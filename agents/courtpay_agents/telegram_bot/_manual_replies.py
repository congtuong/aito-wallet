"""How the Telegram bot answers.

Sending text and photos back — into a direct message or into the group —
and the balance summary.
"""

import logging
import uuid
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from courtpay_agents.database import get_db
from courtpay_agents.models.tenant_member import TenantMember

from courtpay_agents.telegram_bot._manual_common import (
    _format_vnd,
    _reply_text,
    _resolve_self,
)

logger = logging.getLogger(__name__)


async def _send_balance(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    member_info: dict[str, Any],
) -> None:
    """Reply with the caller's balance summary."""
    if member_info.get("requires_tenant_switch"):
        await _reply_text(update, context,
            "⚠️ Bạn thuộc nhiều nhóm. Dùng /switch để chọn nhóm."
        )
        return

    member = await db.get(TenantMember, uuid.UUID(str(member_info["id"])))
    if not member:
        await _reply_text(update, context, "❌ Không tìm thấy thông tin thành viên.")
        return

    # remaining_debt / credit mirror the frontend MemberResponse shape.
    text = (
        f"💼 <b>Số dư của {member.name}</b>\n\n"
        f"<b>Balance:</b> <code>{_format_vnd(member.balance)}</code> VND\n"
    )
    await _reply_text(update, context, text, parse_mode=ParseMode.HTML)

async def handle_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /balance — show balance, remaining_debt, credit."""
    if not update.message or not update.effective_user:
        return

    async for db in get_db():
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info:
            await _reply_text(update, context, "❌ Tài khoản chưa liên kết. Dùng /start để liên kết.")
            break
        await _send_balance(db, update, context, member_info)
        break
