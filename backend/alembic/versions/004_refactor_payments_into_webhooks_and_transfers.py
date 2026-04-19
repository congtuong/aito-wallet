"""Refactor payments into webhooks and transfer lifecycle.

Revision ID: 004_refactor_payments_into_webhooks_and_transfers
Revises: 003_add_user_bank_accounts_and_transfer_requests
Create Date: 2026-04-17
"""

import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "004_refactor_payments_into_webhooks_and_transfers"
down_revision = "003_add_user_bank_accounts_and_transfer_requests"
branch_labels = None
depends_on = None


manual_payments = sa.table(
    "manual_payments",
    sa.column("id", sa.UUID()),
    sa.column("tenant_id", sa.UUID()),
    sa.column("member_id", sa.UUID()),
    sa.column("amount", sa.Integer()),
    sa.column("source", sa.String()),
    sa.column("status", sa.String()),
    sa.column("verified_by", sa.UUID()),
    sa.column("description", sa.Text()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


payment_webhooks = sa.table(
    "payment_webhooks",
    sa.column("id", sa.UUID()),
    sa.column("tenant_id", sa.UUID()),
    sa.column("provider", sa.String()),
    sa.column("parser_type", sa.String()),
    sa.column("provider_transaction_id", sa.String()),
    sa.column("status", sa.String()),
    sa.column("matched_transfer_id", sa.UUID()),
    sa.column("parsed_payload", postgresql.JSONB()),
    sa.column("raw_payload", postgresql.JSONB()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


transfers = sa.table(
    "transfers",
    sa.column("id", sa.UUID()),
    sa.column("tenant_id", sa.UUID()),
    sa.column("from_member_id", sa.UUID()),
    sa.column("to_member_id", sa.UUID()),
    sa.column("amount", sa.Integer()),
    sa.column("description", sa.Text()),
    sa.column("created_by", sa.UUID()),
    sa.column("status", sa.String()),
    sa.column("settlement_method", sa.String()),
    sa.column("completed_at", sa.DateTime(timezone=True)),
    sa.column("settled_by_webhook_id", sa.UUID()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


bank_transfer_requests = sa.table(
    "bank_transfer_requests",
    sa.column("id", sa.UUID()),
    sa.column("tenant_id", sa.UUID()),
    sa.column("payer_member_id", sa.UUID()),
    sa.column("receiver_member_id", sa.UUID()),
    sa.column("amount", sa.Integer()),
    sa.column("description", sa.Text()),
    sa.column("transfer_content", sa.String()),
    sa.column("transfer_id", sa.UUID()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    op.create_table(
        "manual_payments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("member_id", sa.UUID(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("verified_by", sa.UUID(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["verified_by"], ["tenant_members.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_manual_payments_tenant_id", "manual_payments", ["tenant_id"])
    op.create_index("ix_manual_payments_member_id", "manual_payments", ["member_id"])

    op.create_table(
        "payment_webhooks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("parser_type", sa.String(), nullable=False),
        sa.Column("provider_transaction_id", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="received"),
        sa.Column("matched_transfer_id", sa.UUID(), nullable=True),
        sa.Column(
            "parsed_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["matched_transfer_id"], ["transfers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payment_webhooks_tenant_id", "payment_webhooks", ["tenant_id"])
    op.create_index("ix_payment_webhooks_provider", "payment_webhooks", ["provider"])
    op.create_index(
        "ix_payment_webhooks_provider_transaction_id",
        "payment_webhooks",
        ["provider_transaction_id"],
    )
    op.create_index(
        "ix_payment_webhooks_matched_transfer_id",
        "payment_webhooks",
        ["matched_transfer_id"],
    )

    op.add_column("transfers", sa.Column("status", sa.String(), nullable=True))
    op.add_column(
        "transfers",
        sa.Column("settlement_method", sa.String(), nullable=True),
    )
    op.add_column(
        "transfers",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "transfers",
        sa.Column("settled_by_webhook_id", sa.UUID(), nullable=True),
    )
    op.create_index("ix_transfers_status", "transfers", ["status"])

    op.add_column(
        "bank_transfer_requests",
        sa.Column("transfer_id", sa.UUID(), nullable=True),
    )
    op.create_index(
        "ix_bank_transfer_requests_transfer_id",
        "bank_transfer_requests",
        ["transfer_id"],
        unique=True,
    )
    op.create_foreign_key(
        "fk_bank_transfer_requests_transfer_id",
        "bank_transfer_requests",
        "transfers",
        ["transfer_id"],
        ["id"],
    )

    connection = op.get_bind()

    existing_payments = connection.execute(
        sa.text(
            """
            SELECT id, tenant_id, member_id, amount, source, status, verified_by, description,
                   transaction_id, provider, raw_payload, created_at
            FROM payments
            """
        )
    ).mappings()
    for row in existing_payments:
        source = row["source"] or "manual"
        provider = row["provider"] or source
        if source == "manual":
            connection.execute(
                manual_payments.insert().values(
                    id=row["id"],
                    tenant_id=row["tenant_id"],
                    member_id=row["member_id"],
                    amount=row["amount"],
                    source=source,
                    status=row["status"],
                    verified_by=row["verified_by"],
                    description=row["description"],
                    created_at=row["created_at"],
                )
            )
            continue

        connection.execute(
            payment_webhooks.insert().values(
                id=row["id"],
                tenant_id=row["tenant_id"],
                provider=provider,
                parser_type="LegacyPayment",
                provider_transaction_id=row["transaction_id"],
                status="applied" if row["status"] == "verified" else row["status"],
                matched_transfer_id=None,
                parsed_payload=row["raw_payload"] or {},
                raw_payload=row["raw_payload"],
                created_at=row["created_at"],
            )
        )

    connection.execute(
        sa.text(
            """
            UPDATE transfers
            SET status = 'completed',
                settlement_method = 'manual',
                completed_at = COALESCE(completed_at, created_at)
            WHERE status IS NULL
            """
        )
    )

    existing_requests = connection.execute(
        sa.text(
            """
            SELECT id, tenant_id, payer_member_id, receiver_member_id, amount, description, created_at
            FROM bank_transfer_requests
            WHERE transfer_id IS NULL
            """
        )
    ).mappings()
    for row in existing_requests:
        transfer_id = uuid.uuid4()
        connection.execute(
            transfers.insert().values(
                id=transfer_id,
                tenant_id=row["tenant_id"],
                from_member_id=row["payer_member_id"],
                to_member_id=row["receiver_member_id"],
                amount=row["amount"],
                description=row["description"],
                created_by=row["payer_member_id"],
                status="pending",
                settlement_method="bank_transfer",
                completed_at=None,
                settled_by_webhook_id=None,
                created_at=row["created_at"],
            )
        )
        connection.execute(
            bank_transfer_requests.update()
            .where(bank_transfer_requests.c.id == row["id"])
            .values(
                transfer_id=transfer_id,
                transfer_content=f"BM{transfer_id.hex.upper()}",
            )
        )

    op.alter_column("transfers", "status", nullable=False)
    op.alter_column("transfers", "settlement_method", nullable=False)
    op.alter_column("bank_transfer_requests", "transfer_id", nullable=False)

    op.drop_column("bank_transfer_requests", "status")
    op.drop_table("payments")


def downgrade() -> None:
    raise NotImplementedError("Downgrade is not supported for this refactor migration")
