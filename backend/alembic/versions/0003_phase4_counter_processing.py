"""Phase 4 schema: add counter_id and active counter token partial unique index

Revision ID: 0003_phase4_counter_processing
Revises: 0002_phase3_queues
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase4_counter_processing"
down_revision: Union[str, None] = "0002_phase3_queues"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "queue_tokens",
        sa.Column(
            "counter_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.create_foreign_key(
        "fk_queue_tokens_counter_id",
        "queue_tokens",
        "counters",
        ["counter_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_queue_tokens_counter_id",
        "queue_tokens",
        ["counter_id"],
    )
    op.create_index(
        "uq_active_counter_token",
        "queue_tokens",
        ["counter_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('called', 'serving') AND counter_id IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_active_counter_token", table_name="queue_tokens")
    op.drop_index("ix_queue_tokens_counter_id", table_name="queue_tokens")
    op.drop_constraint(
        "fk_queue_tokens_counter_id", "queue_tokens", type_="foreignkey"
    )
    op.drop_column("queue_tokens", "counter_id")
