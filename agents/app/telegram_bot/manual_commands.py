"""Manual `/`-command handlers that bypass the LLM agent.

When the LLM token budget is exhausted the agent path is useless. These
commands let the user still:
  - /balance  — see their balance, remaining_debt, credit
  - /debt     — list debt pairs in both directions
  - /debt @name — admin-only: list another member's debt pairs
  - /settle   — bulk-create settlement batches (one per counterparty I owe),
                each delivered as a VietQR image
  - /settle @name — same but for a single chosen counterparty

All commands query the same PostgreSQL instance that the backend uses (no
service-to-service HTTP), with the `app` role granted to both containers.

Patterns copied from:
  - `backend/app/services/settlements/service.py` for the debt-pair aggregation
    and the settlement-batch creation flow.
  - `backend/app/routers/settlements.py` for the bank-config fallback chain
    when resolving a bank account for the VietQR.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from app.database import get_db
from app.models.bank_config import BankConfig
from app.models.settlement import SettlementBatch, settlement_batch_transfers
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.telegram_bot.auth import get_linked_member
from app.telegram_bot.vietqr import generate_qr_image

logger = logging.getLogger(__name__)

# Transfer statuses that still represent outstanding (un-settled) debt.
ACTIVE_TRANSFER_STATUSES = ("pending", "progressing", "partially_paid")


# ────────────────────────────── helpers ──────────────────────────────


def _format_vnd(amount: int) -> str:
    """Format an integer VND amount with thousand separators (vi-VN style)."""
    return f"{amount:,}".replace(",", ".")


async def _resolve_self(db: AsyncSession, telegram_user_id: int) -> dict[str, Any] | None:
    """Resolve the calling member. Returns None if unlinked / tenant switch needed."""
    member_info = await get_linked_member(db, telegram_user_id)
    if not member_info:
        return None
    if member_info.get("requires_tenant_switch"):
        return {"requires_tenant_switch": True}
    return member_info


async def _is_admin(db: AsyncSession, member_id: uuid.UUID) -> bool:
    """Check whether the calling member has admin/owner role."""
    stmt = select(TenantMember.role).where(TenantMember.id == member_id)
    role = (await db.execute(stmt)).scalar_one_or_none()
    return role in ("admin", "owner")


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


async def _group_transfers_by_counterparty(
    db: AsyncSession,
    transfers: list[Transfer],
    counterparty_col: Any,
) -> list[dict]:
    """Group transfers by counterparty and compute aggregated totals."""
    grouped: dict[uuid.UUID, list[Transfer]] = {}
    for t in transfers:
        cp_id = getattr(t, counterparty_col.key)
        grouped.setdefault(cp_id, []).append(t)

    pairs: list[dict] = []
    for cp_id, items in grouped.items():
        member = await db.get(TenantMember, cp_id)
        total = sum(t.amount for t in items)
        paid = sum(t.paid_amount for t in items)
        pairs.append(
            {
                "counterparty_id": cp_id,
                "counterparty_name": member.name if member else "Unknown",
                "total_amount": total,
                "paid_amount": paid,
                "remaining_amount": total - paid,
                "transfer_count": len(items),
            }
        )
    pairs.sort(key=lambda p: p["remaining_amount"], reverse=True)
    return pairs


def _format_debt_message(
    member_name: str,
    owed: list[dict],
    owed_by: list[dict],
) -> str:
    """Format the /debt output as HTML for Telegram."""
    total_owed = sum(p["remaining_amount"] for p in owed)
    total_owed_by = sum(p["remaining_amount"] for p in owed_by)
    net = total_owed_by - total_owed

    lines: list[str] = [f"💰 <b>Công nợ của {member_name}</b>", ""]
    lines.append(
        f"<b>Tôi nợ:</b> <code>{_format_vnd(total_owed)}</code> VND  ·  "
        f"<b>Người khác nợ tôi:</b> <code>{_format_vnd(total_owed_by)}</code> VND"
    )
    lines.append(
        f"<b>Ròng:</b> <code>{_format_vnd(abs(net))}</code> VND "
        f"({'được nhận' if net >= 0 else 'phải trả'})"
    )
    lines.append("")

    if owed:
        lines.append(f"<b>📤 Tôi nợ ({len(owed)}):</b>")
        for p in owed:
            lines.append(
                f"  • <b>{p['counterparty_name']}</b> — "
                f"<code>{_format_vnd(p['remaining_amount'])}</code> VND "
                f"({p['transfer_count']} khoản)"
            )
    else:
        lines.append("<i>Không có khoản nợ nào.</i>")
    lines.append("")

    if owed_by:
        lines.append(f"<b>📥 Người khác nợ tôi ({len(owed_by)}):</b>")
        for p in owed_by:
            lines.append(
                f"  • <b>{p['counterparty_name']}</b> — "
                f"<code>{_format_vnd(p['remaining_amount'])}</code> VND "
                f"({p['transfer_count']} khoản)"
            )
    else:
        lines.append("<i>Không ai nợ bạn.</i>")

    return "\n".join(lines)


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
    net = 0
    for t in original_transfers:
        remaining = t.amount - t.paid_amount
        if t.from_member_id == from_member_id:
            net += remaining
        else:
            net -= remaining

    if net == 0:
        # All debts cancel out — nothing to settle.
        return None

    if net < 0:
        # The other direction is the actual debtor.
        from_member_id, to_member_id = to_member_id, from_member_id
        net = -net

    now = datetime.now(timezone.utc)
    for t in original_transfers:
        t.status = "completed"
        t.paid_amount = t.amount
        t.completed_at = now
        if t.description:
            t.description = f"{t.description} (settled by net settlement)"
        else:
            t.description = "Settled by net settlement"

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


def _is_group_chat(update: Update) -> bool:
    """True if the update came from a group / supergroup / channel."""
    chat = update.effective_chat
    return bool(chat and chat.type in ("group", "supergroup", "channel"))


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
        user = update.effective_user
        if user:
            try:
                await context.bot.send_message(
                    chat_id=user.id, text=text, **kwargs
                )
            except Exception as e:
                logger.warning("Failed to DM user %s: %s", user.id, e)
        if update.message:
            await _reply_text(update, context,
                "✅ Đã gửi chi tiết qua tin nhắn riêng.",
                **kwargs,
            )
        return
    if update.message:
        await _reply_text(update, context, text, **kwargs)


async def _reply_photo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    photo_buf,
    caption: str,
    **kwargs,
) -> None:
    """Photo counterpart to `_reply_text`. In groups, DM the photo + caption."""
    if _is_group_chat(update):
        user = update.effective_user
        if user:
            try:
                photo_buf.seek(0)
                await context.bot.send_photo(
                    chat_id=user.id, photo=photo_buf, caption=caption, **kwargs
                )
            except Exception as e:
                logger.warning("Failed to DM photo to user %s: %s", user.id, e)
        if update.message:
            await _reply_text(update, context,
                "✅ Đã gửi QR tất toán qua tin nhắn riêng.",
                **kwargs,
            )
        return
    if update.message:
        await update.message.reply_photo(
            photo=photo_buf, caption=caption, **kwargs
        )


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


# ────────────────────────────── handlers ──────────────────────────────


async def handle_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /balance — show balance, remaining_debt, credit."""
    if not update.message or not update.effective_user:
        return

    async for db in get_db():
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info:
            await _reply_text(update, context, "❌ Tài khoản chưa liên kết. Dùng /start để liên kết.")
            break
        if member_info.get("requires_tenant_switch"):
            await _reply_text(update, context,
                "⚠️ Bạn thuộc nhiều nhóm. Dùng /switch để chọn nhóm."
            )
            break

        member = await db.get(TenantMember, uuid.UUID(str(member_info["id"])))
        if not member:
            await _reply_text(update, context, "❌ Không tìm thấy thông tin thành viên.")
            break

        # remaining_debt / credit mirror the frontend MemberResponse shape.
        text = (
            f"💼 <b>Số dư của {member.name}</b>\n\n"
            f"<b>Balance:</b> <code>{_format_vnd(member.balance)}</code> VND\n"
        )
        await _reply_text(update, context, text, parse_mode=ParseMode.HTML)
        break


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
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info:
            await _reply_text(update, context, "❌ Tài khoản chưa liên kết.")
            break
        if member_info.get("requires_tenant_switch"):
            await _reply_text(update, context,
                "⚠️ Bạn thuộc nhiều nhóm. Dùng /switch trước."
            )
            break

        tenant_id = uuid.UUID(str(member_info["tenant_id"]))
        caller_id = uuid.UUID(str(member_info["id"]))
        caller_name = member_info["member_name"]

        target_member: TenantMember | None = None
        if name_query:
            if not await _is_admin(db, uuid.UUID(str(member_info["id"]))):
                await _reply_text(update, context,
                    "❌ Chỉ admin/owner mới có thể xem công nợ của thành viên khác."
                )
                break
            resolved = await _resolve_target_member(db, tenant_id, name_query, caller_id)
            if resolved is None:
                await _reply_text(update, context,
                    f"❌ Không tìm thấy thành viên nào khớp với '{name_query}'."
                )
                break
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
                break
            target_member = resolved

        target_id = target_member.id if target_member else caller_id
        target_name = target_member.name if target_member else caller_name

        owed, owed_by = await _fetch_pairs_for(db, tenant_id, target_id)
        text = _format_debt_message(target_name, owed, owed_by)
        await _reply_text(update, context, text, parse_mode=ParseMode.HTML)
        break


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
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info:
            await _reply_text(update, context, "❌ Tài khoản chưa liên kết.")
            break
        if member_info.get("requires_tenant_switch"):
            await _reply_text(update, context,
                "⚠️ Bạn thuộc nhiều nhóm. Dùng /switch trước."
            )
            break

        tenant_id = uuid.UUID(str(member_info["tenant_id"]))
        caller_id = uuid.UUID(str(member_info["id"]))

        target_member: TenantMember | None = None
        if name_query:
            if not await _is_admin(db, uuid.UUID(str(member_info["id"]))):
                await _reply_text(update, context,
                    "❌ Chỉ admin/owner mới có thể tạo tất toán cho thành viên khác."
                )
                break
            resolved = await _resolve_target_member(db, tenant_id, name_query, caller_id)
            if resolved is None:
                await _reply_text(update, context,
                    f"❌ Không tìm thấy thành viên nào khớp với '{name_query}'."
                )
                break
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
                break
            target_member = resolved

        # Determine debtor: caller for self-settle, target for admin-settle.
        from_member_id = target_member.id if target_member else caller_id
        from_label = target_member.name if target_member else "bạn"

        # Find all counterparties that from_member owes.
        owed, _ = await _fetch_pairs_for(db, tenant_id, from_member_id)
        if not owed:
            await _reply_text(update, context,
                f"✅ {from_label} không có khoản nợ nào cần tất toán."
            )
            break

        if target_member:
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
                break
            await _send_qr_message(update, context, db, batch)
        else:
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
                break

            for batch in created:
                await _send_qr_message(update, context, db, batch)

        break


async def handle_settle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handle inline-keyboard picks for /settle @ambiguousName."""
    query = update.callback_query
    await query.answer()

    if not query.data or not query.data.startswith("settle_pick:"):
        return
    if not update.effective_user:
        return

    target_id = uuid.UUID(query.data.split(":", 1)[1])

    async for db in get_db():
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info or member_info.get("requires_tenant_switch"):
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break

        tenant_id = uuid.UUID(str(member_info["tenant_id"]))
        caller_id = uuid.UUID(str(member_info["id"]))

        target = await db.get(TenantMember, target_id)
        if not target or target.tenant_id != tenant_id:
            await query.edit_message_text("❌ Không tìm thấy thành viên.")
            break

        # Direction: caller owes target? Find out by checking Transfer.from=caller, to=target.
        owed, _ = await _fetch_pairs_for(db, tenant_id, caller_id)
        owes_target = any(p["counterparty_id"] == target_id for p in owed)
        if owes_target:
            from_id, to_id = caller_id, target_id
        else:
            # Check reverse — target owes caller (admin paying on their behalf?).
            from_id, to_id = target_id, caller_id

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
            break

        # Replace the picker message with a short confirmation; QR comes in a
        # follow-up reply from this same handler scope.
        await query.edit_message_text(
            f"✅ Đã tạo batch tất toán với {target.name}: "
            f"<code>{_format_vnd(batch.total_amount)}</code> VND",
            parse_mode=ParseMode.HTML,
        )

        # Re-create a minimal update.message wrapper for _send_qr_message.
        # We re-use the original message's chat so reply_photo lands in the
        # same conversation.
        if update.message:
            await _send_qr_message(update, context, db, batch)
        elif query.message:
            # Just send the QR via the bot directly to the chat.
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
                    chat_id=query.message.chat_id,
                    photo=qr_buf,
                    caption=(
                        f"✅ <b>Tất toán với {target.name}</b>\n"
                        f"<b>Số tiền:</b> <code>{_format_vnd(batch.total_amount)}</code> VND\n"
                        f"<b>Nội dung CK:</b> <code>{transfer_content}</code>"
                    ),
                    parse_mode=ParseMode.HTML,
                )
            else:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=(
                        f"⚠️ Batch <code>{batch.id.hex[:8]}</code> đã tạo nhưng "
                        "chưa có cấu hình ngân hàng."
                    ),
                    parse_mode=ParseMode.HTML,
                )
        break


async def handle_debt_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handle inline-keyboard picks for /debt @ambiguousName."""
    query = update.callback_query
    await query.answer()

    if not query.data or not query.data.startswith("debt_pick:"):
        return
    if not update.effective_user:
        return

    target_id = uuid.UUID(query.data.split(":", 1)[1])

    async for db in get_db():
        member_info = await _resolve_self(db, update.effective_user.id)
        if not member_info or member_info.get("requires_tenant_switch"):
            await query.edit_message_text("❌ Tài khoản chưa liên kết.")
            break
        if not await _is_admin(db, uuid.UUID(str(member_info["id"]))):
            await query.edit_message_text("❌ Chỉ admin/owner mới có thể xem của người khác.")
            break

        tenant_id = uuid.UUID(str(member_info["tenant_id"]))
        target = await db.get(TenantMember, target_id)
        if not target or target.tenant_id != tenant_id:
            await query.edit_message_text("❌ Không tìm thấy thành viên.")
            break

        owed, owed_by = await _fetch_pairs_for(db, tenant_id, target_id)
        text = _format_debt_message(target.name, owed, owed_by)
        await query.edit_message_text(text, parse_mode=ParseMode.HTML)
        break


def register(application) -> None:
    """Wire /balance, /debt, /settle command handlers + their callbacks.

    Safe fallback path when the LLM agent budget is exhausted.
    """
    from telegram.ext import CommandHandler, CallbackQueryHandler

    application.add_handler(CommandHandler("balance", handle_balance))
    application.add_handler(CommandHandler("debt", handle_debt))
    application.add_handler(CommandHandler("settle", handle_settle))
    application.add_handler(CallbackQueryHandler(handle_settle_callback, pattern=r"^settle:"))
    application.add_handler(CallbackQueryHandler(handle_debt_callback, pattern=r"^debt_pick:"))
