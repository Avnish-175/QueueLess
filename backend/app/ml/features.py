"""Feature extraction for wait-time prediction with join-time snapshots."""

import hashlib
from datetime import datetime
from uuid import UUID

import pandas as pd
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.organization import Counter, CounterStatus, Service
from app.models.queue import Queue, QueueEvent, QueueEventType, QueueToken, TokenStatus

FEATURE_SCHEMA_VERSION = 2

FEATURE_COLUMNS = [
    "waiting_ahead",
    "estimated_service_minutes",
    "hist_avg_duration_minutes",
    "recent_avg_duration_minutes",
    "queue_workload",
    "hour_of_day",
    "day_of_week",
    "service_code_id",
]


def encode_service_code(code_prefix: str) -> int:
    """Deterministic numeric encoding for service code prefix."""
    digest = hashlib.sha256(code_prefix.strip().upper().encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 10000


async def _get_service_duration_stats(
    db: AsyncSession,
    organization_id: UUID,
    service_id: UUID,
    before_time: datetime | None = None,
) -> tuple[float | None, float | None]:
    """Return completed service-duration averages known by before_time."""
    stmt = (
        select(QueueToken.service_started_at, QueueToken.completed_at)
        .join(Queue, QueueToken.queue_id == Queue.id)
        .where(
            Queue.organization_id == organization_id,
            Queue.service_id == service_id,
            QueueToken.status == TokenStatus.SERVED,
            QueueToken.service_started_at.is_not(None),
            QueueToken.completed_at.is_not(None),
        )
        .order_by(QueueToken.completed_at.desc())
        .limit(200)
    )
    if before_time is not None:
        stmt = stmt.where(QueueToken.completed_at <= before_time)

    rows = (await db.execute(stmt)).all()
    durations = [
        (completed - started).total_seconds() / 60.0
        for started, completed in rows
        if completed >= started
    ]
    if not durations:
        return None, None
    return sum(durations) / len(durations), sum(durations[:10]) / min(len(durations), 10)


async def _count_waiting_ahead_at_join(
    db: AsyncSession, queue_id: UUID, token_number: int, joined_at: datetime
) -> int:
    """Reconstruct tokens still ahead at this token's join timestamp."""
    candidate = aliased(QueueToken)
    skipped_before = exists(
        select(QueueEvent.id).where(
            QueueEvent.queue_token_id == candidate.id,
            QueueEvent.event_type == QueueEventType.TOKEN_SKIPPED,
            QueueEvent.created_at <= joined_at,
        )
    )
    stmt = select(func.count(candidate.id)).where(
        candidate.queue_id == queue_id,
        candidate.token_number < token_number,
        candidate.joined_at < joined_at,
        (
            candidate.service_started_at.is_(None)
            | (candidate.service_started_at > joined_at)
        ),
        candidate.cancelled_at.is_(None) | (candidate.cancelled_at > joined_at),
        ~skipped_before,
    )
    return int((await db.execute(stmt)).scalar_one())


async def count_current_waiting_ahead(
    db: AsyncSession, token: QueueToken
) -> int:
    """Count currently waiting/called tokens ahead; used only by live fallback."""
    result = await db.execute(
        select(func.count(QueueToken.id)).where(
            QueueToken.queue_id == token.queue_id,
            QueueToken.token_number < token.token_number,
            QueueToken.status.in_((TokenStatus.WAITING, TokenStatus.CALLED)),
        )
    )
    return int(result.scalar_one())


async def extract_live_features(
    db: AsyncSession, token: QueueToken, queue: Queue, service: Service
) -> dict[str, float]:
    """Build the same join-time feature snapshot used by supervised training.

    The model predicts total wait from joined_at. The predictor subtracts elapsed
    time since joined_at to produce the remaining-wait estimate.
    """
    waiting_ahead = await _count_waiting_ahead_at_join(
        db, queue.id, token.token_number, token.joined_at
    )
    hist_avg, recent_avg = await _get_service_duration_stats(
        db, queue.organization_id, service.id, before_time=token.joined_at
    )
    estimated = float(service.estimated_service_minutes)
    historical = hist_avg if hist_avg is not None else estimated
    recent = recent_avg if recent_avg is not None else historical

    return {
        "waiting_ahead": float(waiting_ahead),
        "estimated_service_minutes": estimated,
        "hist_avg_duration_minutes": float(historical),
        "recent_avg_duration_minutes": float(recent),
        "queue_workload": float(waiting_ahead) * float(historical),
        "hour_of_day": float(token.joined_at.hour),
        "day_of_week": float(token.joined_at.weekday()),
        "service_code_id": float(encode_service_code(service.code_prefix)),
    }


async def build_training_dataframe(
    db: AsyncSession, organization_id: UUID
) -> pd.DataFrame:
    """Build organization-scoped chronological training data using join-time features."""
    stmt = (
        select(QueueToken, Queue, Service)
        .join(Queue, QueueToken.queue_id == Queue.id)
        .join(Service, Queue.service_id == Service.id)
        .where(
            Queue.organization_id == organization_id,
            QueueToken.joined_at.is_not(None),
            QueueToken.service_started_at.is_not(None),
            QueueToken.service_started_at >= QueueToken.joined_at,
        )
        .order_by(QueueToken.joined_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    records: list[dict[str, float]] = []

    for token, queue, service in rows:
        waiting_ahead = await _count_waiting_ahead_at_join(
            db, queue.id, token.token_number, token.joined_at
        )
        hist_avg, recent_avg = await _get_service_duration_stats(
            db, organization_id, service.id, before_time=token.joined_at
        )
        estimated = float(service.estimated_service_minutes)
        historical = hist_avg if hist_avg is not None else estimated
        recent = recent_avg if recent_avg is not None else historical
        target_total_wait = (
            token.service_started_at - token.joined_at
        ).total_seconds() / 60.0

        records.append(
            {
                "waiting_ahead": float(waiting_ahead),
                "estimated_service_minutes": estimated,
                "hist_avg_duration_minutes": float(historical),
                "recent_avg_duration_minutes": float(recent),
                "queue_workload": float(waiting_ahead) * float(historical),
                "hour_of_day": float(token.joined_at.hour),
                "day_of_week": float(token.joined_at.weekday()),
                "service_code_id": float(encode_service_code(service.code_prefix)),
                "target_wait_minutes": float(target_total_wait),
            }
        )

    return pd.DataFrame(records)
