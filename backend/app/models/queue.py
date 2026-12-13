"""Queue, QueueToken, and QueueEvent SQLAlchemy models."""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


class QueueStatus(str, enum.Enum):
    """Operational status of a daily service queue."""

    OPEN = "open"
    PAUSED = "paused"
    CLOSED = "closed"


class TokenStatus(str, enum.Enum):
    """Lifecycle status of a digital queue token."""

    WAITING = "waiting"
    CALLED = "called"
    SERVING = "serving"
    SERVED = "served"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class QueueEventType(str, enum.Enum):
    """Audit event types for queue token transitions."""

    TOKEN_CREATED = "token_created"
    TOKEN_CANCELLED = "token_cancelled"
    TOKEN_CALLED = "token_called"
    SERVICE_STARTED = "service_started"
    SERVICE_COMPLETED = "service_completed"
    TOKEN_SKIPPED = "token_skipped"
    TOKEN_RECALLED = "token_recalled"


class Queue(Base, TimestampMixin):
    """Daily service queue for an organization's service."""

    __tablename__ = "queues"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "service_id",
            "queue_date",
            name="uq_org_service_queue_date",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    queue_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[QueueStatus] = mapped_column(
        Enum(
            QueueStatus,
            name="queue_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=QueueStatus.OPEN,
        nullable=False,
    )
    last_token_number: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    tokens: Mapped[list["QueueToken"]] = relationship(
        back_populates="queue", cascade="all, delete-orphan"
    )


class QueueToken(Base, TimestampMixin):
    """Digital token issued to a customer for a specific queue."""

    __tablename__ = "queue_tokens"
    __table_args__ = (
        UniqueConstraint("queue_id", "token_number", name="uq_queue_token_number"),
        Index(
            "uq_active_customer_queue_token",
            "queue_id",
            "customer_id",
            unique=True,
            postgresql_where=text("status IN ('waiting', 'called', 'serving')"),
        ),
        Index(
            "uq_active_counter_token",
            "counter_id",
            unique=True,
            postgresql_where=text(
                "status IN ('called', 'serving') AND counter_id IS NOT NULL"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    queue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("queues.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    counter_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("counters.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    token_number: Mapped[int] = mapped_column(Integer, nullable=False)
    token_code: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[TokenStatus] = mapped_column(
        Enum(
            TokenStatus,
            name="token_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=TokenStatus.WAITING,
        index=True,
        nullable=False,
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    called_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    service_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    queue: Mapped["Queue"] = relationship(back_populates="tokens")
    events: Mapped[list["QueueEvent"]] = relationship(
        back_populates="token", cascade="all, delete-orphan"
    )


class QueueEvent(Base):
    """Immutable audit log of token lifecycle transitions."""

    __tablename__ = "queue_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    queue_token_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("queue_tokens.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    event_type: Mapped[QueueEventType] = mapped_column(
        Enum(
            QueueEventType,
            name="queue_event_type",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    metadata_json: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    token: Mapped["QueueToken"] = relationship(back_populates="events")
