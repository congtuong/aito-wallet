import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from app.models.tenant_member import TenantMember
from app.models.notification import Notification
from app.models.agents import TelegramLink
from app.services.transfers.service import TransferService
from app.tasks.queue import TaskQueue
from app.tasks.worker import send_debt_notification_job
from tests.conftest import TestSession


class MockTaskQueue(TaskQueue):
    """InMemory mock queue for verifying enqueue operations without Redis."""

    def __init__(self):
        self.enqueued_jobs = []

    async def enqueue(self, job_name: str, *args, **kwargs) -> None:
        self.enqueued_jobs.append((job_name, args, kwargs))


@pytest.mark.asyncio
async def test_transfer_creation_enqueues_background_job():
    """Transfer creation pushes a job to the TaskQueue instead of executing synchronously."""
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    created_by = uuid.uuid4()

    mock_session = AsyncMock()
    mock_queue = MockTaskQueue()

    service = TransferService(mock_session, queue=mock_queue)

    # Mock internal SQLAlchemy/DB operations to bypass DB write in this mock unit test
    with patch.object(service, "repo", spec=service.repo) as mock_repo:
        mock_repo.create = AsyncMock()

        with patch("app.services.transfers.service.recalculate", new_callable=AsyncMock):
            with patch("app.services.transfers.service.log_activity", new_callable=AsyncMock):

                await service.create(
                    tenant_id=tenant_id,
                    cash_out_id=None,
                    from_id=from_member_id,
                    to_id=to_member_id,
                    amount=150_000,
                    description="Drinks splitting",
                    created_by=created_by,
                    status="pending",
                    recalculate_balances=False,
                )

                # Verify exactly 1 job was enqueued in our queue instead of running synchronously
                assert len(mock_queue.enqueued_jobs) == 1
                job_name, args, kwargs = mock_queue.enqueued_jobs[0]

                assert job_name == "send_debt_notification_job"
                assert args[0] == str(tenant_id)
                assert args[1] == str(from_member_id)
                assert args[2] == str(to_member_id)
                assert args[3] == 150_000
                assert args[4] == "Drinks splitting"
                assert args[5] == str(created_by)


@pytest.mark.asyncio
async def test_arq_worker_job_execution(db_session):
    """The background ARQ worker job successfully processes and sends direct Telegram notifications."""
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    user_id = uuid.uuid4()

    # Create target database entries
    debtor = TenantMember(
        id=from_member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Worker Debtor",
        balance=0,
        joined_at=datetime.now(),
    )
    creditor = TenantMember(
        id=to_member_id,
        tenant_id=tenant_id,
        name="Worker Creditor",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([debtor, creditor])

    tg_link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="12345678",
        telegram_user_id="87654321",
    )
    db_session.add(tg_link)
    await db_session.flush()

    # Simulate creating the base transfer in DB (which worker will query)
    from app.models.transfer import Transfer
    transfer = Transfer(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=250_000,
        description="Worker test expense",
        created_by=to_member_id,
        status="pending",
    )
    db_session.add(transfer)
    await db_session.commit()

    # Mock configuration settings and HTTP responses for worker run
    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "worker-token"):
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Patch the worker's async_session to use our SQLite memory test session
            with patch("app.tasks.worker.async_session", TestSession):
                # Execute the ARQ Worker function directly to simulate standard worker behavior
                await send_debt_notification_job(
                    ctx={},
                    tenant_id=str(tenant_id),
                    from_id=str(from_member_id),
                    to_id=str(to_member_id),
                    amount=250_000,
                    desc="Worker test expense",
                    created_by=str(to_member_id),
                )

            # Assert notifications were generated and saved in DB
            from sqlalchemy import select
            stmt = select(Notification).where(
                Notification.member_id == from_member_id,
                Notification.type == "debt_transfer_created",
            )
            result = await db_session.execute(stmt)
            notifications = list(result.scalars().all())

            assert len(notifications) == 1
            assert "Worker test expense" in notifications[0].message
            assert "250,000" in notifications[0].message

            # Assert direct Telegram HTTP deliver was successfully hit
            mock_post.assert_called_once()
            call_url = mock_post.call_args[0][0]
            call_json = mock_post.call_args[1]["json"]

            assert "https://api.telegram.org/botworker-token/sendMessage" == call_url
            assert "12345678" == call_json["chat_id"]
            assert "Worker Debtor" in call_json["text"]
            assert "250,000" in call_json["text"]
