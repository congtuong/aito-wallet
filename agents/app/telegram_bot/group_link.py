"""`/link_group <token>` command — bind a Telegram chat to a tenant.

Multi-group per tenant. Two safety checks before persistence:
  1. Caller must be group admin (creator or administrator) verified via
     `getChatMember`.
  2. The chat must not already be linked to a different tenant (the DB
     composite UNIQUE permits cross-tenant same-chat rows; the app
     enforces one-tenant-per-chat for clarity in notifications).

Token: single-use, 10-min expiry. Created by the web settings UI
(`POST /api/tenants/{id}/telegram/group-link-token`).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from telegram.constants import ChatMemberStatus
from telegram.ext import ContextTypes

from app.database import get_db
from app.models.tenant_telegram_group import (
    TenantGroupLinkToken,
    TenantTelegramGroup,
)

logger = logging.getLogger(__name__)


async def handle_link_group(update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Wire a Telegram chat to the tenant bound to a one-time token."""
    if not update.effective_chat or update.effective_chat.type == "private":
        if update.message:
            await update.message.reply_text(
                "❌ Lệnh này chỉ chạy trong group chat."
            )
        return

    if not context.args or len(context.args) != 1:
        if update.message:
            await update.message.reply_text(
                "Cách dùng:\n"
                "1. Vào CourtPay web → Cài đặt → Telegram Group → Generate token\n"
                "2. Quay lại group này, chạy: <code>/link_group &lt;token&gt;</code>",
                parse_mode="HTML",
            )
        return

    token = context.args[0].strip()
    chat_id = str(update.effective_chat.id)
    user_id = update.effective_user.id if update.effective_user else None
    if user_id is None:
        return

    try:
        # 1. Verify caller is group admin before doing any DB work.
        member = await context.bot.get_chat_member(
            chat_id=chat_id, user_id=user_id
        )
        if member.status not in (
            ChatMemberStatus.OWNER,
            ChatMemberStatus.ADMINISTRATOR,
        ):
            if update.message:
                await update.message.reply_text(
                    "❌ Chỉ group admin mới liên kết được."
                )
            return

        async for db in get_db():
            # 2. Resolve and validate token.
            token_row = await db.scalar(
                select(TenantGroupLinkToken).where(
                    TenantGroupLinkToken.token == token
                )
            )
            if token_row is None or token_row.used_at is not None:
                if update.message:
                    await update.message.reply_text(
                        "❌ Token không hợp lệ hoặc đã dùng."
                    )
                break
            if datetime.now(timezone.utc) > token_row.expires_at.replace(
                tzinfo=timezone.utc
            ):
                if update.message:
                    await update.message.reply_text(
                        "❌ Token đã hết hạn. Tạo token mới."
                    )
                break

            # 3. Squat check: chat must not be linked to a different tenant.
            squat = await db.scalar(
                select(TenantTelegramGroup).where(
                    TenantTelegramGroup.telegram_chat_id == chat_id,
                    TenantTelegramGroup.tenant_id != token_row.tenant_id,
                )
            )
            if squat is not None:
                if update.message:
                    await update.message.reply_text(
                        "❌ Group này đã liên kết với tenant khác."
                    )
                break

            # 4. Upsert by (tenant_id, chat_id); re-link refreshes title/timestamp.
            existing = await db.scalar(
                select(TenantTelegramGroup).where(
                    TenantTelegramGroup.tenant_id == token_row.tenant_id,
                    TenantTelegramGroup.telegram_chat_id == chat_id,
                )
            )
            now = datetime.now(timezone.utc)
            chat_title = update.effective_chat.title
            if existing is not None:
                existing.telegram_chat_title = chat_title
                existing.linked_at = now
            else:
                db.add(
                    TenantTelegramGroup(
                        tenant_id=token_row.tenant_id,
                        telegram_chat_id=chat_id,
                        telegram_chat_title=chat_title,
                        linked_by_user_id=token_row.created_by_user_id,
                    )
                )

            token_row.used_at = now
            await db.commit()

            if update.message:
                await update.message.reply_text(
                    f"✅ Group <b>{chat_title}</b> đã liên kết với tenant.",
                    parse_mode="HTML",
                )
            break
    except Exception as exc:
        logger.warning("link_group failed: %s", exc, exc_info=True)
        if update.message:
            await update.message.reply_text(
                "❌ Lỗi khi liên kết. Thử lại sau."
            )
