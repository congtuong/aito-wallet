import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select

from courtpay.models.payment import PaymentWebhook
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.payments.service import PaymentService
from tests.conftest import create_closed_invoice
from courtpay.services.payments.sepay import SePayParser


@pytest.mark.asyncio
class TestPaymentService:
    """Test suite for Payment service with user-based webhooks."""

    async def test_process_webhook_unmatched_when_no_prefix(
        self,
        db_session,
        user,
        tenant,
        member,
    ):
        """Should mark webhook as unmatched when content has no BM/STL prefix."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_123",
            "transferType": "in",
            "description": "Top up",
        }

        auth_header = f"Apikey {user.webhook_secret}"
        webhook = await service.process_webhook(
            user.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook.status == "unmatched"
        assert webhook.tenant_id is None

    async def test_process_webhook_matches_transfer(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """Should match webhook to transfer via BM prefix content."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create a pending transfer
        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=100000,
            description="Test transfer",
            status="pending",
            settlement_method="bank_transfer",
        )

        payload = {
            "transferAmount": 100000,
            "content": f"BM{transfer.id.hex.upper()}",
            "id": "txn_match",
            "transferType": "in",
            "description": "Payment",
        }

        auth_header = f"Apikey {user.webhook_secret}"
        webhook = await service.process_webhook(
            user.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook.status == "matched"
        assert webhook.matched_transfer_id == transfer.id
        assert webhook.tenant_id == tenant.id

    async def test_process_webhook_completion_notifies_both_sides(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """Settling a transfer tells the payer what closed and the creditor money arrived.

        The webhook applies the payment through ``apply_payment``, which never
        reaches ``complete_batch``'s notification branch. Without both copies a
        bank receipt moves the ledger invisibly: the debtor cannot tell the
        debt is closed and the creditor cannot tell the webhook ran.
        """
        from courtpay.models.notification import Notification
        from courtpay.services.notifications.dispatchers import NotificationContent
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=100000,
            description="Test transfer",
            status="pending",
            settlement_method="bank_transfer",
        )

        payload = {
            "transferAmount": 100000,
            "content": f"BM{transfer.id.hex.upper()}",
            "id": "txn_settle_notify",
            "transferType": "in",
            "description": "Payment",
        }
        webhook = await service.process_webhook(
            user.id,
            "sepay",
            payload,
            auth_header=f"Apikey {user.webhook_secret}",
        )

        assert webhook.status == "matched"
        await db_session.refresh(transfer)
        assert transfer.status == "completed"

        async def _rows(member_id, notif_type):
            return list(
                (
                    await db_session.execute(
                        select(Notification).where(
                            Notification.tenant_id == tenant.id,
                            Notification.member_id == member_id,
                            Notification.type == notif_type,
                        )
                    )
                )
                .scalars()
                .all()
            )

        payer_rows = await _rows(member.id, "settlement_confirmed")
        assert len(payer_rows) == 1
        payer_copy = payer_rows[0]
        assert payer_copy.notif_metadata["amount"] == 100000
        assert payer_copy.notif_metadata["remaining_amount"] == 0
        assert "qua chuyển khoản ngân hàng" in payer_copy.message
        payer_content = NotificationContent.from_notification(payer_copy)
        assert any("không cần làm gì thêm" in note for note in payer_content.notes())

        payee_rows = await _rows(receive_member.id, "settlement_received")
        assert len(payee_rows) == 1
        payee_copy = payee_rows[0]
        assert payee_copy.notif_metadata["amount"] == 100000
        assert payee_copy.notif_metadata["payer_name"] == "Test Member"
        assert "từ Test Member" in payee_copy.message
        assert "qua chuyển khoản ngân hàng" in payee_copy.message

    async def test_process_webhook_partial_payment_notifies_both_with_remaining(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """An installment closes nothing, yet both sides still hear about it."""
        from courtpay.models.notification import Notification
        from courtpay.services.notifications.dispatchers import NotificationContent
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=100000,
            description="Test transfer",
            status="pending",
            settlement_method="bank_transfer",
        )

        payload = {
            "transferAmount": 40000,
            "content": f"BM{transfer.id.hex.upper()}",
            "id": "txn_partial_notify",
            "transferType": "in",
            "description": "Payment",
        }
        webhook = await service.process_webhook(
            user.id,
            "sepay",
            payload,
            auth_header=f"Apikey {user.webhook_secret}",
        )

        assert webhook.status == "matched"
        await db_session.refresh(transfer)
        assert transfer.status == "partially_paid"
        assert transfer.paid_amount == 40000

        async def _one(member_id, notif_type):
            rows = list(
                (
                    await db_session.execute(
                        select(Notification).where(
                            Notification.tenant_id == tenant.id,
                            Notification.member_id == member_id,
                            Notification.type == notif_type,
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(rows) == 1
            return rows[0]

        payer_copy = await _one(member.id, "settlement_confirmed")
        assert payer_copy.notif_metadata["remaining_amount"] == 60000
        assert "còn 60,000 VND" in payer_copy.message
        assert not any(
            "không cần làm gì thêm" in note
            for note in NotificationContent.from_notification(payer_copy).notes()
        )

        payee_copy = await _one(receive_member.id, "settlement_received")
        assert payee_copy.notif_metadata["remaining_amount"] == 60000
        assert "còn 60,000 VND" in payee_copy.message
        payee_notes = NotificationContent.from_notification(payee_copy).notes()
        assert any("60,000 VND chưa thanh toán" in note for note in payee_notes)
        assert not any("thanh toán phần còn lại" in note for note in payee_notes)
        assert not any("không cần làm gì thêm" in note for note in payee_notes)

    async def test_webhook_created_batch_does_not_ask_creditor_to_confirm(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """A batch the webhook creates is paid immediately, so ask nothing.

        ``cancel_batch`` leaves the debt open by design, so the next webhook
        has to build a batch through ``get_or_create_batch``. That creation
        used to enqueue "Yêu cầu tất toán mới" with an actionable confirm
        button for a batch paid in the same call — and pressing it fails
        against a non-pending batch.
        """
        from courtpay.models.notification import Notification
        from courtpay.models.settlement import SettlementBatch
        from courtpay.services.settlements.service import SettlementService
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=100000,
            description="Test transfer",
            status="pending",
            settlement_method="bank_transfer",
        )
        batch = (
            await db_session.execute(
                select(SettlementBatch).where(
                    SettlementBatch.tenant_id == tenant.id,
                    SettlementBatch.from_member_id == member.id,
                    SettlementBatch.to_member_id == receive_member.id,
                    SettlementBatch.status == "pending",
                )
            )
        ).scalar_one()
        settlements = SettlementService(db_session)
        await settlements.cancel_batch(batch.id, tenant.id, member.id)

        async def _settle_requests():
            return list(
                (
                    await db_session.execute(
                        select(Notification).where(
                            Notification.tenant_id == tenant.id,
                            Notification.type == "settlement_created",
                        )
                    )
                )
                .scalars()
                .all()
            )

        requests_before = len(await _settle_requests())

        webhook = await service.process_webhook(
            user.id,
            "sepay",
            {
                "transferAmount": 100000,
                "content": f"BM{transfer.id.hex.upper()}",
                "id": "txn_after_cancel",
                "transferType": "in",
                "description": "Payment",
            },
            auth_header=f"Apikey {user.webhook_secret}",
        )

        assert webhook.status == "matched"
        assert len(await _settle_requests()) == requests_before

        received = list(
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.tenant_id == tenant.id,
                        Notification.member_id == receive_member.id,
                        Notification.type == "settlement_received",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(received) == 1
        assert (
            await settlements._find_pending_batch(tenant.id, member.id, receive_member.id)
            is None
        )

    async def test_webhook_notifications_reach_email_worker(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """End to end: the webhook's two rows are actually emailed by the worker.

        Enqueueing is not delivery. The ARQ cron ``process_notification_outbox``
        drains the rows, and the SMTP channel only exists when
        ``EMAIL_ENABLED``/``SMTP_HOST`` are on and each recipient has a linked
        account with ``notify_email``. This pins the whole chain, so a prod
        "webhook ran but no mail" report can be localized to config, worker,
        or the message itself.
        """
        from unittest.mock import AsyncMock, patch

        from courtpay.auth.password import hash_password
        from courtpay.models.notification import Notification
        from courtpay.models.user import User
        from courtpay.services.notifications.dispatchers import EmailDispatcher
        from courtpay.services.notifications.worker import process_notification_outbox
        from courtpay.services.transfers.service import TransferService

        payer_user = User(
            email="payer@example.com",
            password_hash=hash_password("Pass123!"),
            name="Payer",
            notify_email=True,
        )
        payee_user = User(
            email="payee@example.com",
            password_hash=hash_password("Pass123!"),
            name="Receiver",
            notify_email=True,
        )
        db_session.add_all([payer_user, payee_user])
        await db_session.flush()
        member.user_id = payer_user.id
        receive_member.user_id = payee_user.id
        await db_session.flush()

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=50000,
            description="Test transfer",
            status="pending",
            settlement_method="bank_transfer",
        )

        service = PaymentService(db_session, SePayParser())
        sent: list = []

        with (
            patch("courtpay.config.settings.EMAIL_ENABLED", True),
            patch("courtpay.config.settings.SMTP_HOST", "smtp.example.com"),
            patch.object(EmailDispatcher, "_send_sync", staticmethod(sent.append)),
            patch(
                "courtpay.services.notifications.worker.async_session"
            ) as session_cm,
        ):
            session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
            session_cm.return_value.__aexit__ = AsyncMock(return_value=None)

            webhook = await service.process_webhook(
                user.id,
                "sepay",
                {
                    "transferAmount": 50000,
                    "content": f"BM{transfer.id.hex.upper()}",
                    "id": "txn_email_e2e",
                    "transferType": "in",
                    "description": "Payment",
                },
                auth_header=f"Apikey {user.webhook_secret}",
            )
            assert webhook.status == "matched"

            await process_notification_outbox(ctx={})

        recipients = sorted(message["To"] for message in sent)
        assert recipients == ["payee@example.com", "payer@example.com"]
        subjects = {message["To"]: message["Subject"] for message in sent}
        assert subjects["payer@example.com"] == "Đã ghi nhận thanh toán"
        assert subjects["payee@example.com"] == "Đã nhận thanh toán"

        rows = list(
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.tenant_id == tenant.id,
                        Notification.member_id.in_((member.id, receive_member.id)),
                    )
                )
            )
            .scalars()
            .all()
        )
        emailed = [row for row in rows if "email" in row.delivery_status]
        assert len(emailed) == 2
        assert all(
            row.delivery_status["email"]["status"] == "sent" for row in emailed
        )

    async def test_process_webhook_duplicate_transaction_ignored(
        self,
        db_session,
        user,
        tenant,
        member,
    ):
        """Should ignore duplicate webhook transactions."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_dup",
            "transferType": "in",
            "description": "First",
        }

        auth_header = f"Apikey {user.webhook_secret}"
        webhook1 = await service.process_webhook(
            user.id, "sepay", payload, auth_header=auth_header
        )
        assert webhook1.status == "unmatched"

        # Duplicate webhook (same transaction_id) returns the same webhook
        webhook2 = await service.process_webhook(
            user.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook2.id == webhook1.id

    async def test_process_webhook_rejects_invalid_secret(
        self,
        db_session,
        user,
        tenant,
    ):
        """Should reject webhook with invalid secret."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 100000,
            "content": "test",
            "id": "txn_bad",
            "transferType": "in",
        }

        auth_header = "Apikey wrong_secret"
        with pytest.raises(ValueError, match="Invalid authentication"):
            await service.process_webhook(
                user.id, "sepay", payload, auth_header=auth_header
            )

    async def test_record_manual_payment_requires_an_invoice_debt(
        self,
        db_session,
        tenant,
        member,
    ):
        """Cash is only recorded against debt an invoice created.

        It used to mint a completed top-up credit out of nothing, which is
        money entering the ledger without an invoice.
        """
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        with pytest.raises(ValueError, match="No outstanding invoice debt"):
            await service.record_manual(
                tenant.id,
                member.id,
                150000,
                "Cash payment",
            )

        # Nothing was written: no transfer, no credit, balance untouched.
        rows = (
            await db_session.execute(
                select(Transfer).where(Transfer.tenant_id == tenant.id)
            )
        ).scalars().all()
        assert rows == []

        await db_session.refresh(member)
        assert member.balance == 0

    async def test_record_manual_payment_completes_oldest_pending_transfer(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """Manual cash should complete the oldest pending transfer instead of creating a duplicate."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        _cash_out, pending = await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=receive_member.id,
            debtor_id=member.id,
            total_amount=300000,  # the debtor's share is 150000
        )

        result = await service.record_manual(
            tenant.id,
            member.id,
            150000,
            "Cash received",
        )

        assert result.id == pending.id
        assert result.status == "completed"

        await db_session.refresh(member)
        await db_session.refresh(receive_member)
        assert member.balance == 0
        assert receive_member.balance == 0

    async def test_record_manual_payment_completes_multiple_pending_transfers(
        self,
        db_session,
        tenant,
        member,
        receive_member,
        other_member,
    ):
        """Manual cash should complete oldest transfers with no leftover top-up."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        from datetime import datetime, timedelta

        _cash_out_a, first = await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=receive_member.id,
            debtor_id=member.id,
            total_amount=200000,  # share 100000
        )
        _cash_out_b, second = await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=other_member.id,
            debtor_id=member.id,
            total_amount=100000,  # share 50000
        )
        # FIFO is by created_at: make the ordering explicit.
        first.created_at = datetime.now() - timedelta(minutes=2)
        second.created_at = datetime.now() - timedelta(minutes=1)

        result = await service.record_manual(
            tenant.id,
            member.id,
            150000,
            "Cash received",
        )

        assert result.id == first.id
        assert result.status == "completed"

        await db_session.refresh(first)
        await db_session.refresh(second)
        assert first.status == "completed"
        assert second.status == "completed"

        await db_session.refresh(member)
        await db_session.refresh(receive_member)
        await db_session.refresh(other_member)
        assert member.balance == 0
        assert receive_member.balance == 0
        assert other_member.balance == 0

    async def test_record_manual_payment_rejects_amount_above_the_debt(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """An amount above what is owed is refused, not parked as credit."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        _cash_out, pending = await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=receive_member.id,
            debtor_id=member.id,
            total_amount=200000,  # share 100000
        )

        with pytest.raises(ValueError, match="exceeds the outstanding debt"):
            await service.record_manual(tenant.id, member.id, 150000)

        # The debt is untouched and no credit row was created.
        await db_session.refresh(pending)
        assert pending.status == "pending"
        assert pending.paid_amount == 0

        stmt = select(Transfer).where(Transfer.tenant_id == tenant.id)
        result = await db_session.execute(stmt)
        transfers = result.scalars().all()
        assert len(transfers) == 1  # the debt, unchanged — no credit row
        assert transfers[0].from_member_id == member.id
        assert [t for t in transfers if t.from_member_id is None] == []

        await db_session.refresh(member)
        await db_session.refresh(receive_member)
        assert member.balance == -100_000
        assert receive_member.balance == 100_000

    async def test_record_manual_payment_accepts_underpayment_when_pending_exists(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """If cash cannot cover a pending transfer, it is recorded as a partial payment."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        _cash_out, pending = await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=receive_member.id,
            debtor_id=member.id,
            total_amount=200000,  # share 100000
        )

        result = await service.record_manual(tenant.id, member.id, 50000)

        assert result.id == pending.id
        assert result.status == "partially_paid"
        assert result.paid_amount == 50000

        await db_session.refresh(member)
        assert member.balance == -50000

    async def test_verify_manual_payment(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should verify payment, complete transfer, and update member balance."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create pending payment
        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=200000,
            description="Bank transfer",
            status="pending",
            created_by=member.id,
        )

        # Verify payment
        verified = await service.verify(tenant.id, transfer.id, admin_member.id)

        assert verified.status == "completed"
        assert verified.verified_by == admin_member.id

        # Balance should be updated
        await db_session.refresh(member)
        assert member.balance == 200000

    async def test_reject_manual_payment(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should reject payment without updating balance."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create pending payment
        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=200000,
            description="Suspicious payment",
            status="pending",
            created_by=member.id,
        )

        # Reject payment
        rejected = await service.reject(tenant.id, transfer.id, admin_member.id)

        assert rejected.status == "rejected"
        assert rejected.verified_by == admin_member.id

        # Balance should NOT be updated
        await db_session.refresh(member)
        assert member.balance == 0

    async def test_list_payments_filtered_by_source(
        self,
        db_session,
        user,
        tenant,
        member,
    ):
        """Should list topup transfers filtered by source."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create manual topups directly
        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=100000,
            description="Cash",
            status="completed",
            created_by=member.id,
            source="manual",
            settlement_method="manual",
        )
        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=150000,
            description="Bank",
            status="completed",
            created_by=member.id,
            source="manual",
            settlement_method="manual",
        )

        # Webhook with unmatched content (no BM prefix)
        await service.process_webhook(
            user.id,
            "sepay",
            {
                "transferAmount": 50000,
                "content": member.phone or "0123456789",
                "id": "txn_list",
                "transferType": "in",
                "description": "SePay",
            },
            auth_header=f"Apikey {user.webhook_secret}",
        )

        # Filter by manual
        manual_payments, total = await service.list_payments(tenant.id, source="manual")
        assert len(manual_payments) == 2
        assert total == 2
        assert all(p.source == "manual" for p in manual_payments)

    async def test_list_payments_filtered_by_member(
        self,
        db_session,
        tenant,
        member,
        other_member,
    ):
        """Should list topup transfers filtered by member."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create topup transfers for different members
        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=100000,
            description="Member1 payment",
            status="completed",
            created_by=member.id,
            source="manual",
            settlement_method="manual",
        )
        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=other_member.id,
            amount=150000,
            description="Member2 payment",
            status="completed",
            created_by=other_member.id,
            source="manual",
            settlement_method="manual",
        )

        # Filter by member
        member_payments, total = await service.list_payments(
            tenant.id, member_id=member.id
        )
        assert len(member_payments) == 1
        assert member_payments[0].to_member_id == member.id

        other_payments, total = await service.list_payments(
            tenant.id, member_id=other_member.id
        )
        assert len(other_payments) == 1
        assert other_payments[0].to_member_id == other_member.id

    async def test_list_payments_filtered_by_status(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should list topup transfers filtered by status."""
        from courtpay.services.transfers.service import TransferService

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        pending = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=100000,
            description="Pending payment",
            status="pending",
            created_by=member.id,
        )
        verified = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=150000,
            description="Verified payment",
            status="completed",
            created_by=member.id,
            source="manual",
            settlement_method="manual",
        )

        pending_payments, total = await service.list_payments(
            tenant.id, status="pending"
        )
        assert len(pending_payments) == 1
        assert pending_payments[0].id == pending.id

        completed_payments, total = await service.list_payments(
            tenant.id, status="completed"
        )
        assert len(completed_payments) == 1
        assert completed_payments[0].id == verified.id

        pending_payments, total = await service.list_payments(
            tenant.id, status="pending"
        )
        assert len(pending_payments) == 1
        assert pending_payments[0].id == pending.id

        completed_payments, total = await service.list_payments(
            tenant.id, status="completed"
        )
        assert len(completed_payments) == 1
        assert completed_payments[0].id == verified.id

    async def test_list_payments_excludes_hidden_statuses(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """The count must describe visible rows, not the hidden ones.

        The finance page previously dropped cancelled/rejected rows after
        pagination, so `total` promised pages that held nothing visible.
        """
        from courtpay.services.transfers.service import TransferService

        service = PaymentService(db_session, SePayParser())
        transfers = TransferService(db_session)
        for status in ("completed", "cancelled", "pending"):
            await transfers.create(
                tenant_id=tenant.id,
                cash_out_id=None,
                from_id=None,
                to_id=member.id,
                amount=10_000,
                description=f"{status} top-up",
                status=status,
                created_by=member.id,
            )
        pending = (await service.list_payments(tenant.id, status="pending"))[0][0]
        await service.reject(tenant.id, pending.id, admin_member.id)

        payments, total = await service.list_payments(
            tenant.id, exclude_status=["cancelled", "rejected"]
        )
        assert total == 1
        assert [p.status for p in payments] == ["completed"]


# Fixtures
@pytest_asyncio.fixture
async def user(db_session):
    """Create a test user with webhook_secret."""
    from courtpay.auth.password import hash_password

    u = User(
        email="test@example.com",
        password_hash=hash_password("Pass123!"),
        name="Test User",
        phone="0123456789",
        webhook_secret="test_secret",  # pragma: allowlist secret
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def tenant(db_session):
    """Create a test tenant."""
    from courtpay.models.tenant import Tenant

    tenant = Tenant(name="Test Club", invite_code="TEST001")
    db_session.add(tenant)
    await db_session.flush()
    return tenant


@pytest_asyncio.fixture
async def member(tenant, db_session):
    """Create a test member with phone."""
    from courtpay.models.tenant_member import TenantMember

    member = TenantMember(
        tenant_id=tenant.id,
        name="Test Member",
        phone="0123456789",
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest_asyncio.fixture
async def receive_member(tenant, db_session):
    """Create a receiver member."""
    from courtpay.models.tenant_member import TenantMember

    member = TenantMember(
        tenant_id=tenant.id,
        name="Receiver",
        phone="0987654321",
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest_asyncio.fixture(autouse=True)
async def webhook_owner_administers_tenant(tenant, user, db_session):
    """The SePay secret belongs to an account that runs this tenant.

    A delivery may only settle debt the webhook owner can attest to: the
    creditor themselves, or a tenant admin (the group's treasurer account
    that configured the merchant secret). Tests that exercise matching use
    the admin path.
    """
    from courtpay.models.tenant_member import TenantMember

    db_session.add(
        TenantMember(
            tenant_id=tenant.id,
            user_id=user.id,
            name="Treasurer",
            role="admin",
            balance=0,
        )
    )
    await db_session.flush()


@pytest_asyncio.fixture
async def other_member(tenant, db_session):
    """Create another test member."""
    from courtpay.models.tenant_member import TenantMember

    member = TenantMember(
        tenant_id=tenant.id,
        name="Other Member",
        # Distinct from the other member in this tenant: the phone is the
        # member's identifier and is unique inside a tenant.
        phone="0977777777",
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest_asyncio.fixture
async def admin_member(tenant, db_session):
    """Create an admin member."""
    from courtpay.models.tenant_member import TenantMember

    admin = TenantMember(
        tenant_id=tenant.id,
        name="Admin",
        phone="0111222333",
        balance=0,
        role="admin",
    )
    db_session.add(admin)
    await db_session.flush()
    return admin


@pytest.mark.asyncio
class TestManualTopupGuards:
    """A manual topup is admin-only, and even an admin cannot corrupt a ledger."""

    async def test_negative_amount_is_rejected(self, db_session, tenant, member):
        service = PaymentService(db_session, SePayParser())

        with pytest.raises(ValueError, match="greater than 0"):
            await service.record_manual(tenant.id, member.id, -50_000, "probe")

    async def test_member_from_another_tenant_is_rejected(
        self, db_session, tenant, member
    ):
        """The target must be a live member of the tenant being credited."""
        from courtpay.models.tenant_member import TenantMember

        foreign = TenantMember(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            name="Foreign",
            balance=0,
        )
        db_session.add(foreign)
        await db_session.flush()

        service = PaymentService(db_session, SePayParser())
        with pytest.raises(ValueError, match="not found in this tenant"):
            await service.record_manual(tenant.id, foreign.id, 700_000, "probe")

        await db_session.refresh(foreign)
        assert foreign.balance == 0

    async def test_archived_member_is_rejected(self, db_session, tenant, member):
        from datetime import datetime

        member.archived_at = datetime.now()
        await db_session.flush()

        service = PaymentService(db_session, SePayParser())
        with pytest.raises(ValueError, match="archived member"):
            await service.record_manual(tenant.id, member.id, 100_000, "probe")
