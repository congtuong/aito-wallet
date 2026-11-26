"""Tests for pure channel dispatchers.

Phase 02: each channel exposes ``dispatch(notification) -> None`` that raises
on failure. InAppChannel is a no-op (the row was already inserted by the
outbox writer); TelegramChannel/EmailChannel raise when delivery fails so the
worker can mark status and retry.
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.models.agents import TelegramLink
from courtpay.services.notifications.dispatchers import (
    InAppDispatcher,
    TelegramDispatcher,
    EmailDispatcher,
)


async def _make_notification(db_session, **kwargs) -> Notification:
    """Insert a Notification row directly (skip outbox writer)."""
    defaults = dict(
        tenant_id=uuid.uuid4(),
        member_id=None,
        type="test",
        title="T",
        message="M",
        notif_metadata=None,
        is_read=False,
        delivery_status={"in_app": {"status": "pending"}},
    )
    defaults.update(kwargs)
    notif = Notification(**defaults)
    db_session.add(notif)
    await db_session.flush()
    return notif


# --- InAppDispatcher ---------------------------------------------------------


@pytest.mark.asyncio
async def test_in_app_dispatch_is_noop(db_session):
    """InApp row already inserted by outbox writer — dispatcher marks sent only."""
    notif = await _make_notification(
        db_session,
        delivery_status={"in_app": {"status": "pending", "attempts": 0}},
    )
    dispatcher = InAppDispatcher(db_session)
    await dispatcher.dispatch(notif)  # must not raise


# --- TelegramDispatcher ------------------------------------------------------


@pytest.mark.asyncio
async def test_telegram_dispatch_succeeds_when_member_linked(db_session):
    """TelegramDispatcher sends via Bot API when member has TelegramLink."""
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, user_id=user_id, name="P", balance=0
    )
    link = TelegramLink(user_id=user_id, telegram_chat_id="123", telegram_user_id="456")
    db_session.add_all([member, link])
    await db_session.flush()

    notif = await _make_notification(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        delivery_status={"telegram": {"status": "pending"}},
    )

    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = 200

    with (
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_resp
        await TelegramDispatcher(db_session).dispatch(notif)

    mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_telegram_dispatch_raises_when_bot_token_missing(db_session):
    """TelegramDispatcher raises RuntimeError when TELEGRAM_BOT_TOKEN unset."""
    notif = await _make_notification(
        db_session,
        delivery_status={"telegram": {"status": "pending"}},
    )
    with patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", None):
        with pytest.raises(RuntimeError, match="TELEGRAM_BOT_TOKEN"):
            await TelegramDispatcher(db_session).dispatch(notif)


@pytest.mark.asyncio
async def test_telegram_dispatch_raises_when_member_not_linked(db_session):
    """TelegramDispatcher raises when member has linked user but no TelegramLink."""
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user = User(id=user_id, email="u@example.com", password_hash="x", name="U")
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, user_id=user_id, name="NoTg", balance=0
    )
    db_session.add_all([user, member])
    await db_session.flush()

    notif = await _make_notification(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        delivery_status={"telegram": {"status": "pending"}},
    )
    with patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"):
        with pytest.raises(RuntimeError, match="telegram link"):
            await TelegramDispatcher(db_session).dispatch(notif)


@pytest.mark.asyncio
async def test_telegram_dispatch_raises_on_non_200_response(db_session):
    """TelegramDispatcher raises when Telegram API returns non-200."""
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, user_id=user_id, name="P", balance=0
    )
    link = TelegramLink(user_id=user_id, telegram_chat_id="123", telegram_user_id="456")
    db_session.add_all([member, link])
    await db_session.flush()

    notif = await _make_notification(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        delivery_status={"telegram": {"status": "pending"}},
    )

    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = 400
    mock_resp.text = "bad request"

    with (
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_resp
        with pytest.raises(RuntimeError, match="Telegram API"):
            await TelegramDispatcher(db_session).dispatch(notif)


# --- EmailDispatcher ---------------------------------------------------------


@pytest.mark.asyncio
async def test_email_dispatch_succeeds_when_user_has_email(db_session):
    """EmailDispatcher calls SMTP send when member's user has email."""
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user = User(id=user_id, email="u@example.com", password_hash="x", name="U")
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, user_id=user_id, name="U", balance=0
    )
    db_session.add_all([user, member])
    await db_session.flush()

    notif = await _make_notification(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        delivery_status={"email": {"status": "pending"}},
    )

    with (
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        dispatcher = EmailDispatcher(db_session)
        dispatcher._send_sync = MagicMock()  # block SMTP
        await dispatcher.dispatch(notif)

    dispatcher._send_sync.assert_called_once()


@pytest.mark.asyncio
async def test_email_dispatch_raises_when_disabled(db_session):
    """EmailDispatcher raises when EMAIL_ENABLED=False."""
    notif = await _make_notification(
        db_session,
        delivery_status={"email": {"status": "pending"}},
    )
    with patch("courtpay.config.settings.EMAIL_ENABLED", False):
        with pytest.raises(RuntimeError, match="email disabled"):
            await EmailDispatcher(db_session).dispatch(notif)


@pytest.mark.asyncio
async def test_email_dispatch_raises_when_member_missing(db_session):
    """EmailDispatcher raises when the notification's member cannot be loaded."""
    notif = await _make_notification(
        db_session,
        member_id=uuid.uuid4(),  # non-existent member
        delivery_status={"email": {"status": "pending"}},
    )
    with (
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        with pytest.raises(RuntimeError, match="has no linked user"):
            await EmailDispatcher(db_session).dispatch(notif)


@pytest.mark.asyncio
async def test_email_dispatch_sends_the_action_buttons(db_session):
    """The emailed decision buttons come from prepare(), so deliver() is pure I/O."""
    from courtpay.models.cash_out import CashOut
    from courtpay.services.notifications.outbox import NotificationOutbox

    tenant_id = uuid.uuid4()
    user = User(
        id=uuid.uuid4(), email="voter@example.com", password_hash="x", name="Voter"
    )
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user.id,
        name="Voter",
        balance=0,
    )
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member.id,
        paid_by=member.id,
        title="Court",
        category="court",
        total_amount=100_000,
        discount_amount=0,
        status="pending_approval",
    )
    db_session.add_all([user, member, cash_out])
    await db_session.flush()

    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member.id,
        type="cash_out_approval",
        title="Xác nhận hóa đơn",
        message="Cần bạn xác nhận",
        notif_metadata={
            "cash_out_id": str(cash_out.id),
            "share_amount": 100_000,
            "total_amount": 300_000,
            "required_approvals": 2,
            "participant_count": 3,
            "payer_name": "Payer",
        },
        channels=("in_app", "email"),
    )

    sent = {}
    with (
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        dispatcher = EmailDispatcher(db_session)
        target = await dispatcher.prepare(notif)
        # The worker runs deliver() in parallel on one session, so the button
        # URLs (a DB read) must be resolved during the serial prepare phase.
        assert len(target.links) == 2
        assert [label for label, _variant, _url, _desc in target.links] == [
            "Xác nhận",
            "Từ chối",
        ]
        assert all(description for *_rest, description in target.links)
        dispatcher._send_sync = lambda message: sent.setdefault("message", message)
        with (
            patch.object(
                db_session,
                "execute",
                side_effect=AssertionError("deliver must not query"),
            ),
            patch.object(
                db_session, "get", side_effect=AssertionError("deliver must not query")
            ),
        ):
            await dispatcher.deliver(notif, target)

    html = sent["message"].get_body(preferencelist=("html",)).get_content()
    plain = sent["message"].get_body(preferencelist=("plain",)).get_content()
    assert "/act/" in html and "/act/" in plain
    assert "Xác nhận" in html and "Từ chối" in html
    assert "30 ngày" in html
    for body in (html, plain):
        assert "không phải yêu cầu tất toán" in body
        assert "chưa cần chuyển tiền" in body
        assert "2/3 người" in body
        assert "Tổng hóa đơn" in body and "Người ứng trước" in body and "Payer" in body


def test_closed_email_embeds_the_payment_qr():
    """The closed-bill email carries the VietQR as an inline part, not a URL."""
    from courtpay.services.notifications.dispatchers import (
        BankDetails,
        NotificationContent,
        QR_CID,
    )

    content = NotificationContent(
        title="Hóa đơn đã đóng",
        message="Bạn cần thanh toán 100,000 VND.",
        share_amount=100_000,
        bank=BankDetails("Vietcombank", "970436", "0123456789", "NGUYEN VAN A"),
        deep_link="",
        cta_label="",
        amount_label="Số tiền cần thanh toán",
        kind="cash_out_closed",
        counterparty="An",
        qr_payload="00020101021238570010A000000727",
    )

    message = EmailDispatcher._build_message("member@example.com", "An", content)

    raw = message.as_bytes().decode("utf-8", "replace")
    assert "image/png" in [part.get_content_type() for part in message.walk()]
    html = message.get_body(preferencelist=("html",)).get_content()
    plain = message.get_body(preferencelist=("plain",)).get_content()
    assert f"cid:{QR_CID}" in html
    assert "Mã QR" in plain
    # A CID reference only renders when the part is inline after serialization;
    # contentmanager would otherwise mark a filename-bearing part as attachment.
    assert "Content-Disposition: inline" in raw
    assert f"Content-ID: <{QR_CID}>" in raw
    assert 'filename="courtpay-qr.png"' in raw

    without_qr = NotificationContent(
        title="Hóa đơn đã đóng",
        message="Không có cấu hình ngân hàng.",
        share_amount=100_000,
        bank=BankDetails(None, None, None, None),
        deep_link="",
        cta_label="",
        amount_label="Số tiền cần thanh toán",
        kind="cash_out_closed",
    )
    plain_message = EmailDispatcher._build_message(
        "member@example.com", "An", without_qr
    )
    no_qr_html = plain_message.get_body(preferencelist=("html",)).get_content()
    assert f"cid:{QR_CID}" not in no_qr_html
    assert "courtpay-qr.png" not in plain_message.as_bytes().decode("utf-8", "replace")
    assert "cid:courtpay-logo" in no_qr_html


def test_decision_emails_explain_what_they_are_not():
    """Each decision type says whether it asks for a settlement or only a vote."""
    from courtpay.services.notifications.dispatchers import NotificationContent

    cases = [
        (
            "transfer_approval",
            {"amount": 50_000, "sender_name": "An"},
            "không phải yêu cầu tất toán",
        ),
        (
            "settlement_created",
            {"amount": 200_000, "transfer_count": 2, "from_name": "Bình"},
            "không phải thông báo nợ mới",
        ),
        (
            "cash_out_closed",
            {
                "share_amount": 100_000,
                "total_amount": 300_000,
                "payer_name": "An",
                "qr_payload": "000201010212",
                "transfer_content": "BMABC",
            },
            "Mã QR VietQR đính kèm trong email này",
        ),
    ]
    for kind, metadata, needle in cases:
        notification = Notification(
            tenant_id=uuid.uuid4(),
            member_id=uuid.uuid4(),
            type=kind,
            title="T",
            message="M",
            notif_metadata=metadata,
            is_read=False,
            delivery_status={},
        )
        content = NotificationContent.from_notification(notification)
        assert needle in " ".join(content.notes())
        assert content.detail_pairs()

    closed = Notification(
        tenant_id=uuid.uuid4(),
        member_id=uuid.uuid4(),
        type="cash_out_closed",
        title="T",
        message="M",
        notif_metadata={
            "share_amount": 100_000,
            "payer_name": "An",
            "transfer_content": "BMABC",
        },
        is_read=False,
        delivery_status={},
    )
    pairs = dict(NotificationContent.from_notification(closed).detail_pairs())
    assert pairs["Người nhận tiền"] == "An"
    assert pairs["Nội dung chuyển khoản"] == "BMABC"


# --- NotificationContent ----------------------------------------------------


def test_cash_out_approval_content_uses_approval_copy_and_expense_link():
    """Approval emails/Telegram point at the pending-expense list, not debts."""
    from courtpay.services.notifications.dispatchers import NotificationContent

    notif = Notification(
        tenant_id=uuid.uuid4(),
        member_id=uuid.uuid4(),
        type="cash_out_approval",
        title="Xác nhận hóa đơn: Sân",
        message="Hóa đơn cần bạn xác nhận phần 50,000 VND.",
        notif_metadata={
            "share_amount": 50000,
            "links": {"app": "/t/x/finance", "share": "/t/x/share/expenses"},
        },
        is_read=False,
        delivery_status={},
    )

    from courtpay.services.notifications.dispatchers import audience_link

    with patch(
        "courtpay.services.notifications.dispatchers.settings.FRONTEND_URL",
        "https://app.courtpay.test",
    ):
        content = NotificationContent.from_notification(
            notif, deep_link=audience_link(notif, "member")
        )

    assert content.cta_label == "Mở CourtPay để xác nhận"
    assert content.amount_label == "Phần của bạn"
    assert content.deep_link == "https://app.courtpay.test/t/x/share/expenses"


# --- Telegram HTML escaping --------------------------------------------------


def test_telegram_render_escapes_user_controlled_text():
    """A crafted name/title must not inject HTML into another member's DM.

    The DM is sent with ``parse_mode=HTML``; the title, the message and the
    member's name all come from user input.
    """
    from courtpay.services.notifications.dispatchers import (
        BankDetails,
        NotificationContent,
    )

    content = NotificationContent(
        title='<a href="https://evil.example">Court fee</a>',
        message="<b>pay now</b>",
        share_amount=None,
        bank=BankDetails(None, None, None, None),
        deep_link="https://app.example/t/1/debts?x=1&y=2",
        cta_label="Open <script>",
        amount_label="amount",
    )

    text = TelegramDispatcher._render_text(content, "<i>Mallory</i>")

    assert '<a href="https://evil.example">' not in text
    assert "&lt;a href=" in text
    assert "&lt;b&gt;pay now&lt;/b&gt;" in text
    assert "&lt;i&gt;Mallory&lt;/i&gt;" in text
    # Our own markup survives, and the href keeps its query string.
    assert text.startswith("<b>🔔 ")
    assert 'href="https://app.example/t/1/debts?x=1&amp;y=2"' in text
    assert "&lt;script&gt;" in text


def test_telegram_render_escapes_bank_details():
    """Bank config is admin-editable and rendered as HTML."""
    from courtpay.services.notifications.dispatchers import (
        BankDetails,
        NotificationContent,
    )

    content = NotificationContent(
        title="T",
        message="M",
        share_amount=None,
        bank=BankDetails(
            bank_name="<b>VCB</b>",
            bank_bin="970436",
            bank_account_number="0123",
            bank_account_name='<a href="x">An</a>',
        ),
        deep_link="",
        cta_label="",
        amount_label="amount",
    )

    text = TelegramDispatcher._render_text(content, "An")

    assert "<b>VCB</b>" not in text
    assert "&lt;b&gt;VCB&lt;/b&gt;" in text
    assert "&lt;a href=&quot;x&quot;&gt;An&lt;/a&gt;" in text


# --- Deep links and CTAs -----------------------------------------------------


def _notification_with_link(type_: str = "cash_out_created", **overrides):
    """A row carrying both audience links, as ``enqueue`` now writes them."""
    tenant_id = uuid.uuid4()
    data = dict(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=uuid.uuid4(),
        type=type_,
        title="Hóa đơn mới",
        message="Bạn đã tạo hóa đơn 'Court'.",
        notif_metadata={
            "links": {
                "app": f"/t/{tenant_id}/finance?cashOut=42&tab=activity",
                "share": f"/t/{tenant_id}/share/expenses",
            }
        },
        is_read=False,
        delivery_status={},
    )
    data.update(overrides)
    return Notification(**data), tenant_id


def test_staff_gets_the_app_link_and_members_the_portal():
    """The audience decides the destination; a member never lands on /finance."""
    from courtpay.services.notifications.dispatchers import audience_link

    notification, tenant_id = _notification_with_link()

    assert audience_link(notification, "admin").endswith(
        f"/t/{tenant_id}/finance?cashOut=42&tab=activity"
    )
    assert audience_link(notification, "owner").endswith(
        f"/t/{tenant_id}/finance?cashOut=42&tab=activity"
    )
    assert audience_link(notification, "member").endswith(
        f"/t/{tenant_id}/share/expenses"
    )
    assert audience_link(notification, None).endswith(f"/t/{tenant_id}/share/expenses")


def test_link_reaches_the_rendered_message():
    """The resolved link is what the Telegram button carries."""
    from courtpay.services.notifications.dispatchers import (
        NotificationContent,
        audience_link,
    )

    notification, _ = _notification_with_link()
    link = audience_link(notification, "member")
    content = NotificationContent.from_notification(notification, deep_link=link)

    assert content.deep_link == link
    text = TelegramDispatcher._render_text(content, "An")
    assert f'href="{link}"' in text


def test_email_body_carries_the_same_link():
    from courtpay.services.notifications.dispatchers import (
        NotificationContent,
        audience_link,
    )

    notification, _ = _notification_with_link()
    link = audience_link(notification, "member")
    content = NotificationContent.from_notification(notification, deep_link=link)

    html = EmailDispatcher._render_html("An", content)
    plain = EmailDispatcher._render_plain("An", content)
    assert link in html
    assert link in plain
    assert 'align="center"' in html


def test_event_notification_email_reads_as_an_invitation():
    """An event mail invites an RSVP; it must not read like a payment demand."""
    from courtpay.services.notifications.dispatchers import (
        EmailDispatcher,
        NotificationContent,
        audience_link,
    )

    notification, tenant_id = _notification_with_link(type_="event_reminder")
    notification.notif_metadata = {
        "event_status": "open",
        "links": {
            "app": f"/t/{tenant_id}/events",
            "share": f"/t/{tenant_id}/share/events/evt-1",
        },
    }
    link = audience_link(notification, "member")
    content = NotificationContent.from_notification(notification, deep_link=link)
    html = EmailDispatcher._render_html("An", content)
    plain = EmailDispatcher._render_plain("An", content)

    assert content.cta_label == "Mở CourtPay để xem và điểm danh"
    assert ">Sự kiện<" in html
    assert content.deep_link.endswith(f"/t/{tenant_id}/share/events/evt-1")
    for body in (html, plain):
        assert "không phải yêu cầu thanh toán" in body
        # Only voters get the follow-up expense mail; do not promise it to all.
        assert "những người đã điểm danh sẽ" in body
        assert "Thanh toán ngay" not in body
        assert "Số tiền cần thanh toán" not in body

    # A closed event rejects RSVP, so its reminder must not invite one.
    notification.notif_metadata = {
        **notification.notif_metadata,
        "event_status": "voting_closed",
    }
    closed = NotificationContent.from_notification(
        notification, deep_link=audience_link(notification, "member")
    )
    assert closed.cta_label == "Mở CourtPay để xem chi tiết sự kiện"


def test_approval_notification_keeps_its_own_cta():
    from courtpay.services.notifications.dispatchers import (
        NotificationContent,
        audience_link,
    )

    notification, tenant_id = _notification_with_link(type_="cash_out_approval")
    link = audience_link(notification, "member")
    content = NotificationContent.from_notification(notification, deep_link=link)

    assert content.cta_label == "Mở CourtPay để xác nhận"
    assert content.deep_link.endswith(f"/t/{tenant_id}/share/expenses")


def test_absolute_link_is_not_double_prefixed():
    """An absolute URL stays untouched; a site-root path gets the origin once."""
    from courtpay.services.notifications.dispatchers import audience_link

    notification, tenant_id = _notification_with_link()
    link = audience_link(notification, "admin")
    assert link.count(f"/t/{tenant_id}") == 1
    assert link.startswith("http")

    notification.notif_metadata["links"]["app"] = "https://cdn.example/abs"
    assert audience_link(notification, "admin") == "https://cdn.example/abs"


def test_missing_links_render_no_button():
    """A row without links (unknown type) renders no dead URL."""
    from courtpay.services.notifications.dispatchers import (
        NotificationContent,
        audience_link,
    )

    notification, _ = _notification_with_link(type_="system", notif_metadata={})
    link = audience_link(notification, "admin")
    content = NotificationContent.from_notification(notification, deep_link=link)

    assert link == ""
    assert content.deep_link == ""


@pytest.mark.asyncio
async def test_telegram_prepare_rejects_a_group_chat_link(db_session):
    """A link pointing at a group would broadcast one member's debt to all."""
    notif = await _make_notification(db_session, member_id=uuid.uuid4())
    member = await db_session.get(TenantMember, notif.member_id)
    assert member is None

    user = User(id=uuid.uuid4(), email="group@x.dev", password_hash="x", name="Group")
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=notif.member_id,
        tenant_id=notif.tenant_id,
        user_id=user.id,
        name="Group",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    db_session.add(
        TelegramLink(
            id=uuid.uuid4(),
            user_id=user.id,
            telegram_chat_id="-1001234567890",
            telegram_user_id="tg-group",
        )
    )
    await db_session.flush()

    dispatcher = TelegramDispatcher(db_session)
    with patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"):
        with pytest.raises(RuntimeError, match="group chat"):
            await dispatcher.prepare(notif)


def test_payment_request_email_carries_the_qr_and_is_not_a_new_debt():
    from courtpay.services.notifications.dispatchers import (
        QR_CID,
        NotificationContent,
    )

    notification = Notification(
        tenant_id=uuid.uuid4(),
        member_id=uuid.uuid4(),
        type="settlement_payment_requested",
        title="Yêu cầu thanh toán tất toán",
        message="Chị Lan yêu cầu bạn thanh toán 180,000 VND (2 khoản)",
        notif_metadata={
            "batch_id": str(uuid.uuid4()),
            "amount": 180_000,
            "share_amount": 180_000,
            "transfer_count": 2,
            "transfer_content": "STLABCDEF",
            "qr_payload": "00020101021238570010A000000727",
            "bank_details": {
                "bank_short_name": "Vietcombank",
                "bank_bin": "970436",
                "bank_account_number": "0123456789",
                "bank_account_name": "LAN",
            },
            "from_name": "Chị Lan",
        },
        is_read=False,
        delivery_status={},
    )

    content = NotificationContent.from_notification(notification)
    assert content.amount_label == "Số tiền cần trả"
    assert ("Người nhận tiền", "Chị Lan") in content.detail_pairs()
    assert "không phải khoản nợ mới" in " ".join(content.notes())

    message = EmailDispatcher._build_message(
        "debtor@example.com", "Bạn", content
    )
    assert "image/png" in [part.get_content_type() for part in message.walk()]
    html = message.get_body(preferencelist=("html",)).get_content()
    plain = message.get_body(preferencelist=("plain",)).get_content()
    assert f"cid:{QR_CID}" in html
    assert "STLABCDEF" in plain
