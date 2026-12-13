"""Phase 8A schema: ai_action_approvals table

Revision ID: 0004_phase8a_ai_approvals
Revises: 0003_phase4_counter_processing
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase8a_ai_approvals"
down_revision: Union[str, None] = "0003_phase4_counter_processing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_action_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("tool_name", sa.String(length=64), nullable=False),
        sa.Column("arguments", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.Enum("pending", "approved", "rejected", "executed", "expired", "failed", name="approval_status"), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ai_action_approvals_user_id", "ai_action_approvals", ["user_id"])
    op.create_index("ix_ai_action_approvals_organization_id", "ai_action_approvals", ["organization_id"])
    op.create_index("ix_ai_action_approvals_status", "ai_action_approvals", ["status"])


def downgrade() -> None:
    op.drop_index("ix_ai_action_approvals_status", table_name="ai_action_approvals")
    op.drop_index("ix_ai_action_approvals_organization_id", table_name="ai_action_approvals")
    op.drop_index("ix_ai_action_approvals_user_id", table_name="ai_action_approvals")
    op.drop_table("ai_action_approvals")
    op.execute("DROP TYPE IF EXISTS approval_status")
