"""Merge manual_payments into transfers table.

Revision ID: 005_merge_payments_into_transfers
Revises: 004_refactor_payments_into_webhooks_and_transfers
Create Date: 2026-04-17
"""

from alembic import op
import sqlalchemy as sa


revision = "005_merge_payments_into_transfers"
down_revision = "004_refactor_payments_into_webhooks_and_transfers"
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
    sa.column("source", sa.String()),
    sa.column("completed_at", sa.DateTime(timezone=True)),
    sa.column("settled_by_webhook_id", sa.UUID()),
    sa.column("verified_by", sa.UUID()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    # Add new columns to transfers table
    op.add_column(
        "transfers",
        sa.Column("source", sa.String(), nullable=False, server_default="manual"),
    )
    op.add_column("transfers", sa.Column("verified_by", sa.UUID(), nullable=True))

    connection = op.get_bind()

    # Make from_member_id nullable (SQLite batch mode compatible)
    connection.execute(
        sa.text(
            """
            ALTER TABLE transfers RENAME TO transfers_old
            """
        )
    )

    connection.execute(
        sa.text(
            """
            CREATE TABLE transfers (
                id UUID PRIMARY KEY,
                tenant_id UUID NOT NULL REFERENCES tenants(id),
                cash_out_id UUID REFERENCES cash_outs(id),
                from_member_id UUID REFERENCES tenant_members(id),
                to_member_id UUID NOT NULL REFERENCES tenant_members(id),
                amount INTEGER NOT NULL,
                description TEXT,
                created_by UUID NOT NULL REFERENCES tenant_members(id),
                status VARCHAR NOT NULL DEFAULT 'completed',
                settlement_method VARCHAR NOT NULL DEFAULT 'manual',
                source VARCHAR NOT NULL DEFAULT 'manual',
                completed_at TIMESTAMP WITH TIME ZONE,
                settled_by_webhook_id UUID,
                verified_by UUID REFERENCES tenant_members(id),
                created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
            )
            """
        )
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO transfers (
                id, tenant_id, cash_out_id, from_member_id, to_member_id, amount, description,
                created_by, status, settlement_method, source, completed_at, settled_by_webhook_id,
                verified_by, created_at
            )
            SELECT
                id, tenant_id, cash_out_id, from_member_id, to_member_id, amount, description,
                created_by, status, settlement_method, 'manual', completed_at, settled_by_webhook_id,
                NULL, created_at
            FROM transfers_old
            """
        )
    )

    # Recreate indexes
    connection.execute(
        sa.text("CREATE INDEX ix_transfers_tenant_id ON transfers(tenant_id)")
    )
    connection.execute(
        sa.text("CREATE INDEX ix_transfers_cash_out_id ON transfers(cash_out_id)")
    )
    connection.execute(
        sa.text("CREATE INDEX ix_transfers_from_member_id ON transfers(from_member_id)")
    )
    connection.execute(
        sa.text("CREATE INDEX ix_transfers_to_member_id ON transfers(to_member_id)")
    )
    connection.execute(sa.text("CREATE INDEX ix_transfers_status ON transfers(status)"))

    connection.execute(sa.text("DROP TABLE transfers_old"))

    # Migrate manual_payments to transfers
    existing_manual_payments = connection.execute(
        sa.text(
            """
            SELECT id, tenant_id, member_id, amount, source, status, verified_by, description, created_at
            FROM manual_payments
            """
        )
    ).mappings()

    for row in existing_manual_payments:
        # Map status: verified -> completed, pending -> pending, rejected -> cancelled
        status_mapping = {
            "verified": "completed",
            "pending": "pending",
            "rejected": "cancelled",
        }
        new_status = status_mapping.get(row["status"], "pending")
        source = row["source"] or "manual"

        connection.execute(
            transfers.insert().values(
                id=row["id"],
                tenant_id=row["tenant_id"],
                from_member_id=None,  # Manual payments have no source member (top-up)
                to_member_id=row["member_id"],  # Member receiving the top-up
                amount=row["amount"],
                description=row["description"],
                created_by=row[
                    "member_id"
                ],  # The member who created/is receiving the payment
                status=new_status,
                settlement_method="manual",
                source=source,
                completed_at=None,
                settled_by_webhook_id=None,
                verified_by=row["verified_by"],
                created_at=row["created_at"],
            )
        )

    # Drop the manual_payments table
    op.drop_table("manual_payments")

    # Drop the bank_transfer_requests table
    op.drop_table("bank_transfer_requests")


def downgrade() -> None:
    raise NotImplementedError("Downgrade is not supported for this data migration")
