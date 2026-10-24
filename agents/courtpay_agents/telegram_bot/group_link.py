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

from courtpay_agents.database import get_db
from courtpay_agents.models.tenant_telegram_group import (
    TenantGroupLinkToken,
    TenantTelegramGroup,
)

logger = logging.getLogger(__name__)


async def _reply_link_group(update, text: str, parse_mode: str | None = None) -> None:
    """Reply to the group command, but only when there is a message to reply to."""
    if not update.message:
        return
    if parse_mode is None:
        await update.message.reply_text(text)
    else:
        await update.message.reply_text(text, parse_mode=parse_mode)


async def _is_group_admin(context, chat_id: str, user_id: int) -> bool:
    """Check whether the caller is a group owner or administrator."""
    member = await context.bot.get_chat_member(chat_id=chat_id, user_id=user_id)
    return member.status in (
        ChatMemberStatus.OWNER,
        ChatMemberStatus.ADMINISTRATOR,
    )


async def _resolve_link_token(db, token: str):
    """Fetch the token row for a token string, or None when missing."""
    return await db.scalar(
        select(TenantGroupLinkToken).where(
            TenantGroupLinkToken.token == token
        )
    )


async def _chat_linked_to_other_tenant(db, token_row, chat_id: str):
    """Return the row when this chat is already linked to a different tenant."""
    return await db.scalar(
        select(TenantTelegramGroup).where(
            TenantTelegramGroup.telegram_chat_id == chat_id,
            TenantTelegramGroup.tenant_id != token_row.tenant_id,
        )
    )


async def _upsert_group_link(db, token_row, chat_id: str, chat_title) -> None:
    """Create or refresh the (tenant_id, chat_id) link row and burn the token."""
    existing = await db.scalar(
        select(TenantTelegramGroup).where(
            TenantTelegramGroup.tenant_id == token_row.tenant_id,
            TenantTelegramGroup.telegram_chat_id == chat_id,
        )
    )
    now = datetime.now(timezone.utc)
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


async def _link_group_to_tenant(db, update, token: str, chat_id: str) -> None:
    """Validate the token and persist the chat → tenant link."""
    # 2. Resolve and validate token.
    token_row = await _resolve_link_token(db, token)
    if token_row is None or token_row.used_at is not None:
        await _reply_link_group(update, "❌ Token không hợp lệ hoặc đã dùng.")
        return
    if datetime.now(timezone.utc) > token_row.expires_at.replace(
        tzinfo=timezone.utc
    ):
        await _reply_link_group(update, "❌ Token đã hết hạn. Tạo token mới.")
        return

    # 3. Squat check: chat must not be linked to a different tenant.
    squat = await _chat_linked_to_other_tenant(db, token_row, chat_id)
    if squat is not None:
        await _reply_link_group(update, "❌ Group này đã liên kết với tenant khác.")
        return

    # 4. Upsert by (tenant_id, chat_id); re-link refreshes title/timestamp.
    chat_title = update.effective_chat.title
    await _upsert_group_link(db, token_row, chat_id, chat_title)

    await _reply_link_group(
        update,
        f"✅ Group <b>{chat_title}</b> đã liên kết với tenant.",
        parse_mode="HTML",
    )


async def _link_group_usage(update) -> None:
    """Reply with the `/link_group` usage instructions."""
    await _reply_link_group(
        update,
        "Cách dùng:\n"
        "1. Vào CourtPay web → Cài đặt → Telegram Group → Generate token\n"
        "2. Quay lại group này, chạy: <code>/link_group &lt;token&gt;</code>",
        parse_mode="HTML",
    )


async def _link_group_as_admin(
    update,
    context: ContextTypes.DEFAULT_TYPE,
    token: str,
    chat_id: str,
    user_id: int,
) -> None:
    """Verify the caller is a group admin, then persist the link."""
    # 1. Verify caller is group admin before doing any DB work.
    if not await _is_group_admin(context, chat_id, user_id):
        await _reply_link_group(update, "❌ Chỉ group admin mới liên kết được.")
        return

    async for db in get_db():
        await _link_group_to_tenant(db, update, token, chat_id)
        break


def _is_group_chat(update) -> bool:
    """True when the command was issued in a group chat."""
    return bool(update.effective_chat) and update.effective_chat.type != "private"


def _parse_link_group_token(context) -> str | None:
    """The token argument of `/link_group`, or None when the usage is wrong."""
    if not context.args or len(context.args) != 1:
        return None
    return context.args[0].strip()


def _link_group_caller_id(update) -> int | None:
    """The id of the member that issued the group command."""
    return update.effective_user.id if update.effective_user else None


async def handle_link_group(update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Wire a Telegram chat to the tenant bound to a one-time token."""
    if not _is_group_chat(update):
        await _reply_link_group(update, "❌ Lệnh này chỉ chạy trong group chat.")
        return

    token = _parse_link_group_token(context)
    if token is None:
        await _link_group_usage(update)
        return

    chat_id = str(update.effective_chat.id)
    user_id = _link_group_caller_id(update)
    if user_id is None:
        return

    try:
        await _link_group_as_admin(update, context, token, chat_id, user_id)
    except Exception as exc:
        logger.warning("link_group failed: %s", exc, exc_info=True)
        await _reply_link_group(update, "❌ Lỗi khi liên kết. Thử lại sau.")
