"""Phase 3 schema: queues, queue_tokens, queue_events

Revision ID: 0002_phase3_queues
Revises: 0001_initial_phase2
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase3_queues"
down_revision: Union[str, None] = "0001_initial_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "queues",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
        sa.Column("queue_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Enum("open", "paused", "closed", name="queue_status"), nullable=False, server_default="open"),
        sa.Column("last_token_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "service_id", "queue_date", name="uq_org_service_queue_date"),
    )
    op.create_index("ix_queues_organization_id", "queues", ["organization_id"])
    op.create_index("ix_queues_service_id", "queues", ["service_id"])
    op.create_index("ix_queues_queue_date", "queues", ["queue_date"])

    op.create_table(
        "queue_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("queue_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("queues.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_number", sa.Integer(), nullable=False),
        sa.Column("token_code", sa.String(length=20), nullable=False),
        sa.Column("status", sa.Enum("waiting", "called", "serving", "served", "skipped", "cancelled", name="token_status"), nullable=False, server_default="waiting"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("service_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("queue_id", "token_number", name="uq_queue_token_number"),
    )
    op.create_index("ix_queue_tokens_queue_id", "queue_tokens", ["queue_id"])
    op.create_index("ix_queue_tokens_customer_id", "queue_tokens", ["customer_id"])
    op.create_index("ix_queue_tokens_status", "queue_tokens", ["status"])
    op.create_index(
        "uq_active_customer_queue_token",
        "queue_tokens",
        ["queue_id", "customer_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('waiting', 'called', 'serving')"),
    )

    op.create_table(
        "queue_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("queue_token_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("queue_tokens.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.Enum("token_created", "token_cancelled", "token_called", "service_started", "service_completed", "token_skipped", "token_recalled", name="queue_event_type"), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("performed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_queue_events_queue_token_id", "queue_events", ["queue_token_id"])
    op.create_index("ix_queue_events_created_at", "queue_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("queue_events")
    op.drop_index("uq_active_customer_queue_token", table_name="queue_tokens")
    op.drop_table("queue_tokens")
    op.drop_table("queues")
    op.execute("DROP TYPE IF EXISTS queue_event_type")
    op.execute("DROP TYPE IF EXISTS token_status")
    op.execute("DROP TYPE IF EXISTS queue_status")
