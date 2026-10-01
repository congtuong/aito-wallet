import logging
import uuid
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.tenant_member import TenantMember
from app.models.agents import TelegramLink
from app.services.notifications.protocols import NotificationChannel

logger = logging.getLogger(__name__)


class TelegramChannel(NotificationChannel):
    """Telegram direct message notification channel using the Strategy pattern."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
        notif_metadata: dict | None = None,
    ) -> uuid.UUID | None:
        """Send direct message on Telegram if bot token is set and user is linked."""
        if not settings.TELEGRAM_BOT_TOKEN:
            logger.info(
                "TELEGRAM_BOT_TOKEN is not configured, skipping Telegram notification."
            )
            return None

        # Fetch member
        stmt = select(TenantMember).where(TenantMember.id == member_id)
        result = await self.session.execute(stmt)
        member = result.scalar_one_or_none()

        if not member or not member.user_id:
            logger.info(
                f"Member {member_id} does not have an active user, skipping Telegram."
            )
            return None

        user_id = member.user_id

        # Find Telegram link for user
        link_stmt = select(TelegramLink).where(TelegramLink.user_id == user_id)
        link_result = await self.session.execute(link_stmt)
        link = link_result.scalar_one_or_none()

        if not link or not link.telegram_chat_id:
            logger.info(
                f"User {user_id} has no linked Telegram chat, skipping Telegram."
            )
            return None

        # Construct and send message via Telegram Bot API
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"

        # Format direct message in HTML with personalized greeting
        formatted_message = f"<b>🔔 {title}</b>\n\nChào {member.name}, {message}"

        # Append bill-share details (share amount + bank info) if present
        if notif_metadata:
            share_amount = notif_metadata.get("share_amount")
            bank_details = notif_metadata.get("bank_details") or {}
            extras: list[str] = []
            if isinstance(share_amount, int):
                extras.append(f"💰 Số tiền: <b>{share_amount:,} VND</b>")
            bank_name = bank_details.get("bank_short_name") or bank_details.get(
                "bank_name"
            )
            bank_bin = bank_details.get("bank_bin")
            bank_account_no = bank_details.get("bank_account_number")
            bank_account_name = bank_details.get("bank_account_name")
            if bank_name and bank_bin and bank_account_no:
                extras.append(
                    f"🏦 {bank_name} • {bank_bin} • {bank_account_no}"
                    + (f" • {bank_account_name}" if bank_account_name else "")
                )
            if extras:
                formatted_message += "\n\n" + "\n".join(extras)

        # Append deep link to UI if available
        frontend_url = settings.FRONTEND_URL
        if frontend_url:
            formatted_message += f'\n\n👉 <a href="{frontend_url}/t/{tenant_id}/debts">Nhấn vào đây để tất toán ngay!</a>'

        payload = {
            "chat_id": link.telegram_chat_id,
            "text": formatted_message,
            "parse_mode": "HTML",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(url, json=payload)
                if response.status_code != 200:
                    logger.error(
                        f"Failed to send Telegram message: {response.status_code} - {response.text}"
                    )
                else:
                    logger.info(
                        f"Telegram message sent successfully to chat {link.telegram_chat_id}"
                    )
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}", exc_info=True)

        return None
