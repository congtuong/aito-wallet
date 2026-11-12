"""The settle commands of the Telegram bot.

Settling one pair or a whole batch, and the QR the payer shares.
"""

import html
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from courtpay_agents.database import get_db
from courtpay_agents.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay_agents.models.tenant_member import TenantMember
from courtpay_agents.models.transfer import Transfer
from courtpay_agents.telegram_bot.vietqr import generate_qr_image

from courtpay_agents.telegram_bot._manual_common import (
    _send_qr_message,
    ACTIVE_TRANSFER_STATUSES,
    _fetch_pairs_for,
    _format_vnd,
    _is_admin,
    _parse_pick_target_id,
    _reply_text,
    _resolve_bank_for_batch,
    _resolve_callback_member,
    _resolve_caller,
    _resolve_target_member,
)


def _net_amount(original_transfers: list[Transfer], from_member_id: uuid.UUID) -> int:
    """Net amount owed by `from_member_id` (negative when the other side owes)."""
    net = 0
    for t in original_transfers:
        remaining = t.amount - t.paid_amount
        if t.from_member_id == from_member_id:
            net += remaining
        else:
            net -= remaining
    return net

def _mark_transfers_settled(original_transfers: list[Transfer], now: datetime) -> None:
    """Mark the original transfers as completed by the net settlement."""
    for t in original_transfers:
        t.status = "completed"
        t.paid_amount = t.amount
        t.completed_at = now
        if t.description:
            t.description = f"{t.description} (settled by net settlement)"
        else:
            t.description = "Settled by net settlement"

async def _create_net_settlement(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    created_by: uuid.UUID,
    bank_config_id: uuid.UUID | None = None,
) -> SettlementBatch | None:
    """Mirror backend `create_net_settlement` + bulk-step.

    Steps:
      1. Find pending transfers between the pair (both directions).
      2. Mark originals as completed.
      3. Compute net amount.
      4. Create a synthetic pending Transfer for the net amount.
      5. Create a SettlementBatch linking ONLY the synthetic transfer.

    Returns the created batch, or None if there is no net debt to settle
    (everything offsets to zero).
    """
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.from_member_id.in_([from_member_id, to_member_id]),
        Transfer.to_member_id.in_([from_member_id, to_member_id]),
        Transfer.status.in_(ACTIVE_TRANSFER_STATUSES),
    )
    original_transfers = list((await db.execute(stmt)).scalars().all())

    if not original_transfers:
        return None

    # Compute net: +ve means from_member owes to_member; -ve means opposite.
    net = _net_amount(original_transfers, from_member_id)

    if net == 0:
        # All debts cancel out — nothing to settle.
        return None

    if net < 0:
        # The other direction is the actual debtor.
        from_member_id, to_member_id = to_member_id, from_member_id
        net = -net

    now = datetime.now(timezone.utc)
    _mark_transfers_settled(original_transfers, now)

    synthetic = Transfer(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=net,
        paid_amount=0,
        description="Net settlement",
        created_by=created_by,
        status="pending",
        settlement_method="manual",
        source="net_settlement",
    )
    db.add(synthetic)
    await db.flush()

    batch = SettlementBatch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        total_amount=net,
        transfer_count=1,
        status="pending",
        bank_config_id=bank_config_id,
        created_by=created_by,
    )
    db.add(batch)
    await db.flush()

    await db.execute(
        settlement_batch_transfers.insert().values(
            settlement_batch_id=batch.id, transfer_id=synthetic.id
        )
    )
    await db.flush()
    await db.refresh(batch)
    return batch

async def _resolve_settle_target(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    name_query: str,
) -> tuple[TenantMember | None, bool]:
    """Resolve the `/settle @name` target member.

    Returns (target_member, stop). When `stop` is True a reply was already
    sent and the caller must stop processing.
    """
    if not await _is_admin(db, caller_id):
        await _reply_text(update, context,
            "❌ Chỉ admin/owner mới có thể tạo tất toán cho thành viên khác."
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
                callback_data=f"settle_pick:{m.id}",
            )]
            for m in resolved
        ]
        await _reply_text(update, context,
            f"Có {len(resolved)} thành viên khớp. Chọn một:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return None, True
    return resolved, False

async def _settle_single(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    caller_id: uuid.UUID,
    from_label: str,
    target_member: TenantMember,
) -> None:
    """Create one settlement batch for a chosen counterparty and send its QR."""
    # Single-counterparty settle: from_member owes to target_member
    # (or to caller, depending on direction).
    await _reply_text(update, context,
        f"⏳ Đang tạo batch tất toán với {target_member.name}..."
    )
    batch = await _create_net_settlement(
        db,
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=caller_id,
        created_by=caller_id,
    )
    await db.commit()
    if batch is None:
        await _reply_text(update, context,
            f"✅ {from_label} không có khoản nào cần tất toán với bạn."
        )
        return
    await _send_qr_message(update, context, db, batch)

async def _settle_bulk(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    owed: list[dict],
) -> None:
    """Create one settlement batch per counterparty the caller owes."""
    # Bulk settle: create one batch per counterparty.
    await _reply_text(update, context,
        f"⏳ Đang tạo {len(owed)} batch tất toán..."
    )
    created: list[SettlementBatch] = []
    for pair in owed:
        batch = await _create_net_settlement(
            db,
            tenant_id=tenant_id,
            from_member_id=caller_id,
            to_member_id=pair["counterparty_id"],
            created_by=caller_id,
        )
        if batch is not None:
            created.append(batch)
    await db.commit()

    if not created:
        await _reply_text(update, context,
            "✅ Không có batch nào được tạo (công nợ đã cân bằng)."
        )
        return

    for batch in created:
        await _send_qr_message(update, context, db, batch)

async def _resolve_optional_settle_target(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    name_query: str | None,
) -> tuple[TenantMember | None, bool]:
    """Resolve the `/settle @name` target, if a name was given.

    Returns (target_member, stop).
    """
    if not name_query:
        return None, False
    return await _resolve_settle_target(
        db, update, context, tenant_id, caller_id, name_query
    )

def _settle_debtor_from_target(
    target_member: TenantMember | None,
    caller_id: uuid.UUID,
) -> tuple[uuid.UUID, str]:
    """The debtor member id and its display label for a settle run."""
    if target_member:
        return target_member.id, target_member.name
    return caller_id, "bạn"

async def _handle_settle_for_db(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    name_query: str | None,
) -> None:
    """Create the settlement batch(es) for the caller (or the requested member)."""
    member_info, stop = await _resolve_caller(db, update, context)
    if stop:
        return

    tenant_id = uuid.UUID(str(member_info["tenant_id"]))
    caller_id = uuid.UUID(str(member_info["id"]))

    target_member, stop = await _resolve_optional_settle_target(
        db, update, context, tenant_id, caller_id, name_query
    )
    if stop:
        return

    # Determine debtor: caller for self-settle, target for admin-settle.
    from_member_id, from_label = _settle_debtor_from_target(target_member, caller_id)

    # Find all counterparties that from_member owes.
    owed, _ = await _fetch_pairs_for(db, tenant_id, from_member_id)
    if not owed:
        await _reply_text(update, context,
            f"✅ {from_label} không có khoản nợ nào cần tất toán."
        )
        return

    if target_member:
        await _settle_single(
            db, update, context, tenant_id, from_member_id,
            caller_id, from_label, target_member,
        )
    else:
        await _settle_bulk(db, update, context, tenant_id, caller_id, owed)

async def handle_settle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /settle [name] — create settlement batch(es) and send VietQR.

    Without args: bulk-create one batch per counterparty the caller owes.
    With `@name`: create one batch for the chosen counterparty (admin only
    when targeting another member).
    """
    if not update.message or not update.effective_user:
        return

    name_query = " ".join(context.args).lstrip("@").strip() if context.args else None

    async for db in get_db():
        await _handle_settle_for_db(db, update, context, name_query)
        break

async def _send_qr_via_bot(
    context: ContextTypes.DEFAULT_TYPE,
    db: AsyncSession,
    batch: SettlementBatch,
    target_name: str,
    chat_id,
) -> None:
    """Send the VietQR image (or a bank-config warning) straight to a chat."""
    bank = await _resolve_bank_for_batch(db, batch.tenant_id, batch.to_member_id)
    if bank:
        transfer_content = f"STL{batch.id.hex.upper()}"
        qr_buf = generate_qr_image(
            bank_bin=bank["bank_bin"],
            bank_account_number=bank["bank_account_number"],
            amount=batch.total_amount,
            transfer_content=transfer_content,
        )
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=qr_buf,
            caption=(
                f"✅ <b>Tất toán với {html.escape(str(target_name))}</b>\n"
                f"<b>Số tiền:</b> <code>{_format_vnd(batch.total_amount)}</code> VND\n"
                f"<b>Nội dung CK:</b> <code>{transfer_content}</code>"
            ),
            parse_mode=ParseMode.HTML,
        )
    else:
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                f"⚠️ Batch <code>{batch.id.hex[:8]}</code> đã tạo nhưng "
                "chưa có cấu hình ngân hàng."
            ),
            parse_mode=ParseMode.HTML,
        )

async def _resolve_settle_direction(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    caller_id: uuid.UUID,
    target_id: uuid.UUID,
) -> tuple[uuid.UUID, uuid.UUID]:
    """Return (from_member_id, to_member_id) for the settle direction."""
    # Direction: caller owes target? Find out by checking Transfer.from=caller, to=target.
    owed, _ = await _fetch_pairs_for(db, tenant_id, caller_id)
    owes_target = any(p["counterparty_id"] == target_id for p in owed)
    if owes_target:
        return caller_id, target_id
    # Check reverse — target owes caller (admin paying on their behalf?).
    return target_id, caller_id


async def _resolve_settle_pick_target(
    db: AsyncSession,
    update: Update,
    query,
    target_id: uuid.UUID,
) -> tuple[uuid.UUID, uuid.UUID, TenantMember] | None:
    """Resolve (tenant_id, caller_id, target) for a settle pick; None on failure."""
    member_info = await _resolve_callback_member(db, update, query)
    if member_info is None:
        return None

    tenant_id = uuid.UUID(str(member_info["tenant_id"]))
    caller_id = uuid.UUID(str(member_info["id"]))

    target = await db.get(TenantMember, target_id)
    if not target or target.tenant_id != tenant_id:
        await query.edit_message_text("❌ Không tìm thấy thành viên.")
        return None

    return tenant_id, caller_id, target

async def _deliver_settle_qr(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    db: AsyncSession,
    batch: SettlementBatch,
    target_name: str,
    query,
) -> None:
    """Deliver the VietQR of a settle batch to the conversation."""
    # Re-create a minimal update.message wrapper for _send_qr_message.
    # We re-use the original message's chat so reply_photo lands in the
    # same conversation.
    if update.message:
        await _send_qr_message(update, context, db, batch)
    elif query.message:
        # Just send the QR via the bot directly to the chat.
        await _send_qr_via_bot(
            context, db, batch, target_name, query.message.chat_id
        )

async def _handle_settle_pick(
    db: AsyncSession,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    query,
    target_id: uuid.UUID,
) -> None:
    """Create the settlement batch for a picked /settle target."""
    resolved = await _resolve_settle_pick_target(db, update, query, target_id)
    if resolved is None:
        return
    tenant_id, caller_id, target = resolved

    from_id, to_id = await _resolve_settle_direction(
        db, tenant_id, caller_id, target_id
    )

    batch = await _create_net_settlement(
        db,
        tenant_id=tenant_id,
        from_member_id=from_id,
        to_member_id=to_id,
        created_by=caller_id,
    )
    await db.commit()
    if batch is None:
        await query.edit_message_text(
            f"✅ {target.name} không có khoản nào cần tất toán."
        )
        return

    # Replace the picker message with a short confirmation; QR comes in a
    # follow-up reply from this same handler scope.
    await query.edit_message_text(
        f"✅ Đã tạo batch tất toán với {target.name}: "
        f"<code>{_format_vnd(batch.total_amount)}</code> VND",
        parse_mode=ParseMode.HTML,
    )

    await _deliver_settle_qr(update, context, db, batch, target.name, query)

async def handle_settle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handle inline-keyboard picks for /settle @ambiguousName."""
    query = update.callback_query
    await query.answer()

    target_id = _parse_pick_target_id(query, "settle_pick:")
    if target_id is None:
        return
    if not update.effective_user:
        return

    async for db in get_db():
        await _handle_settle_pick(db, update, context, query, target_id)
        break
