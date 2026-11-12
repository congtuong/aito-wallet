"""The helpers the manual commands share.

These are used by more than one of the command modules — formatting an
amount, resolving the caller, sending a reply — so they live here rather
than in one of the modules that happens to define them first.
"""


import html
import logging
import uuid
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update
from telegram.ext import ContextTypes
from courtpay_agents.models.tenant_member import TenantMember
from courtpay_agents.models.transfer import Transfer
from courtpay_agents.telegram_bot.auth import get_linked_member

from courtpay_agents.models.bank_config import BankConfig
from courtpay_agents.models.settlement import SettlementBatch
from telegram.constants import ParseMode
from courtpay_agents.telegram_bot.vietqr import generate_qr_image

logger = logging.getLogger(__name__)


async def _fetch_pairs_for(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
) -> tuple[list[dict], list[dict]]:
    """Mirror backend `_fetch_pairs_with_transfers` aggregated for both directions.

    Returns (owed, owed_by) where:
      - owed    : list of {counterparty_id, counterparty_name, total_amount,
                           paid_amount, remaining_amount, transfer_count,
                           transfers}
      - owed_by : same shape, but counterparties owe `member_id`.

    Sorted by `remaining_amount` desc so the biggest debts surface first.
    """
    # Debtor side: Transfer.from_member_id == member_id
    owed_stmt = (
        select(Transfer)
        .where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id == member_id,
            Transfer.status.in_(ACTIVE_TRANSFER_STATUSES),
        )
        .order_by(Transfer.created_at.desc())
    )
    owed_pairs = await _group_transfers_by_counterparty(
        db,
        (await db.execute(owed_stmt)).scalars().all(),
        counterparty_col=Transfer.to_member_id,
    )

    # Creditor side: Transfer.to_member_id == member_id
    credit_stmt = (
        select(Transfer)
        .where(
            Transfer.tenant_id == tenant_id,
            Transfer.to_member_id == member_id,
            Transfer.from_member_id.isnot(None),
            Transfer.status.in_(ACTIVE_TRANSFER_STATUSES),
        )
        .order_by(Transfer.created_at.desc())
    )
    owed_by_pairs = await _group_transfers_by_counterparty(
        db,
        (await db.execute(credit_stmt)).scalars().all(),
        counterparty_col=Transfer.from_member_id,
    )

    return owed_pairs, owed_by_pairs

def _format_vnd(amount: int) -> str:
    """Format an integer VND amount with thousand separators (vi-VN style)."""
    return f"{amount:,}".replace(",", ".")

async def _is_admin(db: AsyncSession, member_id: uuid.UUID) -> bool:
    """Check whether the calling member has admin/owner role."""
    stmt = select(TenantMember.role).where(TenantMember.id == member_id)
    role = (await db.execute(stmt)).scalar_one_or_none()
    return role in ("admin", "owner")

def _parse_pick_target_id(query, prefix: str) -> uuid.UUID | None:
    """Parse the member id out of an inline-keyboard pick callback."""
    if not query.data or not query.data.startswith(prefix):
        return None
    return uuid.UUID(query.data.split(":", 1)[1])

async def _reply_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    **kwargs,
) -> None:
    """Reply in DM; if invoked from a group, DM the caller and ack in group.

    Keeps personal debt + bank info out of the public group chat.
    """
    if _is_group_chat(update):
        await _reply_text_in_group(update, context, text, **kwargs)
        return
    if update.message:
        await update.message.reply_text(text, **kwargs)

async def _resolve_bank_for_batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Resolve bank account for QR generation. Mirrors backend's fallback chain:

      1. Tenant default BankConfig (is_default=True)
      2. Any tenant BankConfig
      3. (Skipped: creditor's User.bank_* fields — User model not mirrored
         in agents. The tenant BankConfig fallback covers the common case.)

    Returns dict with bank_bin, bank_account_number, bank_account_name or None.
    """
    # 1. Tenant default
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == tenant_id,
        BankConfig.is_default.is_(True),
    )
    config = (await db.execute(stmt)).scalar_one_or_none()
    if config:
        return {
            "bank_bin": config.bank_bin,
            "bank_account_number": config.bank_account_number,
            "bank_account_name": config.bank_account_name,
        }

    # 2. Any tenant config
    stmt = select(BankConfig).where(BankConfig.tenant_id == tenant_id).limit(1)
    config = (await db.execute(stmt)).scalar_one_or_none()
    if config:
        return {
            "bank_bin": config.bank_bin,
            "bank_account_number": config.bank_account_number,
            "bank_account_name": config.bank_account_name,
        }
    return None

async def _resolve_callback_member(
    db: AsyncSession,
    update: Update,
    query,
) -> dict[str, Any] | None:
    """Resolve the caller of a pick callback; replies and returns None on failure."""
    member_info = await _resolve_self(db, update.effective_user.id)
    if not member_info or member_info.get("requires_tenant_switch"):
        await query.edit_message_text("❌ Tài khoản chưa liên kết.")
        return None
    return member_info

async def _resolve_caller(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> tuple[dict[str, Any] | None, bool]:
    """Resolve the calling member for a manual command.

    Returns (member_info, stop). When `stop` is True a reply was already
    sent and the caller must stop processing.
    """
    member_info = await _resolve_self(db, update.effective_user.id)
    if not member_info:
        await _reply_text(update, context, "❌ Tài khoản chưa liên kết.")
        return None, True
    if member_info.get("requires_tenant_switch"):
        await _reply_text(update, context,
            "⚠️ Bạn thuộc nhiều nhóm. Dùng /switch trước."
        )
        return None, True
    return member_info, False

async def _resolve_self(db: AsyncSession, telegram_user_id: int) -> dict[str, Any] | None:
    """Resolve the calling member. Returns None if unlinked / tenant switch needed."""
    member_info = await get_linked_member(db, telegram_user_id)
    if not member_info:
        return None
    if member_info.get("requires_tenant_switch"):
        return {"requires_tenant_switch": True}
    return member_info

async def _resolve_target_member(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    name_query: str | None,
    current_member_id: uuid.UUID,
) -> TenantMember | list[TenantMember] | None:
    """Resolve a target member for `/debt @name` or `/settle @name`.

    Returns:
      - None: name_query is empty (caller should default to self)
      - TenantMember: single match
      - list[TenantMember]: multiple matches → caller renders picker
    """
    if not name_query:
        return None

    pattern = f"%{name_query.lower()}%"
    stmt = (
        select(TenantMember)
        .where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.id != current_member_id,
            func.lower(TenantMember.name).like(pattern),
        )
        .order_by(TenantMember.name.asc())
        .limit(10)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    if len(rows) == 1:
        return rows[0]
    if len(rows) > 1:
        return rows
    return None


def _group_by_counterparty(
    transfers: list[Transfer], counterparty_col: Any
) -> dict[uuid.UUID, list[Transfer]]:
    """The transfers, bucketed by counterparty."""
    grouped: dict[uuid.UUID, list[Transfer]] = {}
    for t in transfers:
        cp_id = getattr(t, counterparty_col.key)
        grouped.setdefault(cp_id, []).append(t)
    return grouped

def _counterparty_summary(
    cp_id: uuid.UUID, items: list[Transfer], member_name: str
) -> dict:
    """The aggregated totals for one counterparty."""
    total = sum(t.amount for t in items)
    paid = sum(t.paid_amount for t in items)
    return {
        "counterparty_id": cp_id,
        "counterparty_name": member_name,
        "total_amount": total,
        "paid_amount": paid,
        "remaining_amount": total - paid,
        "transfer_count": len(items),
    }

async def _group_transfers_by_counterparty(
    db: AsyncSession,
    transfers: list[Transfer],
    counterparty_col: Any,
) -> list[dict]:
    """Group transfers by counterparty and compute aggregated totals."""
    grouped = _group_by_counterparty(transfers, counterparty_col)

    pairs: list[dict] = []
    for cp_id, items in grouped.items():
        member = await db.get(TenantMember, cp_id)
        pairs.append(
            _counterparty_summary(cp_id, items, member.name if member else "Unknown")
        )
    pairs.sort(key=lambda p: p["remaining_amount"], reverse=True)
    return pairs

def _format_debt_pair_lines(pairs: list[dict]) -> list[str]:
    """One bullet line per debt pair."""
    return [
        f"  • <b>{html.escape(str(p['counterparty_name']))}</b> — "
        f"<code>{_format_vnd(p['remaining_amount'])}</code> VND "
        f"({p['transfer_count']} khoản)"
        for p in pairs
    ]

def _format_owed_section(owed: list[dict]) -> list[str]:
    """Lines of the "Tôi nợ" section."""
    if not owed:
        return ["<i>Không có khoản nợ nào.</i>"]
    return [f"<b>📤 Tôi nợ ({len(owed)}):</b>", *_format_debt_pair_lines(owed)]

def _format_owed_by_section(owed_by: list[dict]) -> list[str]:
    """Lines of the "Người khác nợ tôi" section."""
    if not owed_by:
        return ["<i>Không ai nợ bạn.</i>"]
    return [
        f"<b>📥 Người khác nợ tôi ({len(owed_by)}):</b>",
        *_format_debt_pair_lines(owed_by),
    ]

def _format_debt_message(
    member_name: str,
    owed: list[dict],
    owed_by: list[dict],
) -> str:
    """Format the /debt output as HTML for Telegram."""
    total_owed = sum(p["remaining_amount"] for p in owed)
    total_owed_by = sum(p["remaining_amount"] for p in owed_by)
    net = total_owed_by - total_owed

    lines: list[str] = [
        f"💰 <b>Công nợ của {html.escape(str(member_name))}</b>",
        "",
    ]
    lines.append(
        f"<b>Tôi nợ:</b> <code>{_format_vnd(total_owed)}</code> VND  ·  "
        f"<b>Người khác nợ tôi:</b> <code>{_format_vnd(total_owed_by)}</code> VND"
    )
    lines.append(
        f"<b>Ròng:</b> <code>{_format_vnd(abs(net))}</code> VND "
        f"({'được nhận' if net >= 0 else 'phải trả'})"
    )
    lines.append("")

    lines.extend(_format_owed_section(owed))
    lines.append("")

    lines.extend(_format_owed_by_section(owed_by))

    return "\n".join(lines)

ACTIVE_TRANSFER_STATUSES = ("pending", "progressing", "partially_paid")


def _is_group_chat(update: Update) -> bool:
    """True if the update came from a group / supergroup / channel."""
    chat = update.effective_chat
    return bool(chat and chat.type in ("group", "supergroup", "channel"))

async def _reply_text_in_group(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    **kwargs,
) -> None:
    """DM the caller the text and ack the group."""
    user = update.effective_user
    if user:
        await _dm_user_text(context, user, text, **kwargs)
    if update.message:
        await update.message.reply_text(
            "✅ Đã gửi chi tiết qua tin nhắn riêng.",
        )


async def _dm_user_text(
    context: ContextTypes.DEFAULT_TYPE,
    user,
    text: str,
    **kwargs,
) -> None:
    """Send a text message to the user directly, ignoring failures."""
    try:
        await context.bot.send_message(
            chat_id=user.id, text=text, **kwargs
        )
    except Exception as e:
        logger.warning("Failed to DM user %s: %s", user.id, e)

async def _dm_user_photo(
    context: ContextTypes.DEFAULT_TYPE,
    user,
    photo_buf,
    caption: str,
    **kwargs,
) -> None:
    """Send a photo to the user directly, ignoring failures."""
    try:
        photo_buf.seek(0)
        await context.bot.send_photo(
            chat_id=user.id, photo=photo_buf, caption=caption, **kwargs
        )
    except Exception as e:
        logger.warning("Failed to DM photo to user %s: %s", user.id, e)


async def _send_qr_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: AsyncSession,
    batch: SettlementBatch,
) -> None:
    """Send a confirmation message with VietQR image for a settlement batch.

    In a group chat, the QR is sent via DM to keep financial details private;
    the group only gets a short ack.
    """
    bank = await _resolve_bank_for_batch(db, batch.tenant_id, batch.to_member_id)
    counter = await db.get(TenantMember, batch.to_member_id)

    if not bank:
        await _reply_text(
            update,
            context,
            (
                f"⚠️ Đã tạo batch <code>{batch.id.hex[:8]}</code> nhưng "
                "chưa có cấu hình ngân hàng cho nhóm này.\n"
                "Vui lòng vào web → Cài đặt → Ngân hàng để thêm."
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    transfer_content = f"STL{batch.id.hex.upper()}"
    qr_buf = generate_qr_image(
        bank_bin=bank["bank_bin"],
        bank_account_number=bank["bank_account_number"],
        amount=batch.total_amount,
        transfer_content=transfer_content,
    )

    caption = (
        f"✅ <b>Yêu cầu tất toán</b>\n\n"
        f"<b>Người nhận:</b> {counter.name if counter else 'Unknown'}\n"
        f"<b>Số tiền:</b> <code>{_format_vnd(batch.total_amount)}</code> VND\n"
        f"<b>Ngân hàng:</b> {bank['bank_bin']}\n"
        f"<b>STK:</b> <code>{bank['bank_account_number']}</code>\n"
        f"<b>Chủ TK:</b> {bank['bank_account_name']}\n"
        f"<b>Nội dung CK:</b> <code>{transfer_content}</code>\n\n"
        f"Sau khi chuyển khoản, người nhận xác nhận trên web để hoàn tất."
    )

    await _reply_photo(
        update, context, qr_buf, caption, parse_mode=ParseMode.HTML
    )


async def _reply_photo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    photo_buf,
    caption: str,
    **kwargs,
) -> None:
    """Photo counterpart to `_reply_text`. In groups, DM the photo + caption."""
    if _is_group_chat(update):
        await _reply_photo_in_group(update, context, photo_buf, caption, **kwargs)
        return
    if update.message:
        await update.message.reply_photo(
            photo=photo_buf, caption=caption, **kwargs
        )


async def _reply_photo_in_group(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    photo_buf,
    caption: str,
    **kwargs,
) -> None:
    """DM the caller the photo and ack the group."""
    user = update.effective_user
    if user:
        await _dm_user_photo(context, user, photo_buf, caption, **kwargs)
    if update.message:
        await update.message.reply_text(
            "✅ Đã gửi QR tất toán qua tin nhắn riêng.",
        )
