"""Feature extraction for waiting-time prediction (org-isolated, no data leakage)."""

import hashlib
from datetime import datetime
from uuid import UUID

import pandas as pd
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Service
from app.models.queue import Queue, QueueEvent, QueueEventType, QueueToken, TokenStatus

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
    """Return (historical_avg_minutes, recent_10_avg_minutes) for completed org tokens."""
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
    hist_avg = sum(durations) / len(durations)
    recent_avg = sum(durations[:10]) / len(durations[:10])
    return hist_avg, recent_avg


async def extract_live_features(
    db: AsyncSession, token: QueueToken, queue: Queue, service: Service
) -> dict[str, float]:
    """Extract prediction-time features for a waiting QueueToken."""
    waiting_ahead = (
        await db.execute(
            select(func.count(QueueToken.id)).where(
                QueueToken.queue_id == queue.id,
                QueueToken.status.in_((TokenStatus.WAITING, TokenStatus.CALLED)),
                QueueToken.token_number < token.token_number,
            )
        )
    ).scalar_one()

    hist_avg, recent_avg = await _get_service_duration_stats(
        db, queue.organization_id, service.id
    )
    est = float(service.estimated_service_minutes)
    hist_val = hist_avg if hist_avg is not None else est
    recent_val = recent_avg if recent_avg is not None else hist_val
    workload = float(waiting_ahead) * float(hist_val)

    return {
        "waiting_ahead": float(waiting_ahead),
        "estimated_service_minutes": est,
        "hist_avg_duration_minutes": float(hist_val),
        "recent_avg_duration_minutes": float(recent_val),
        "queue_workload": workload,
        "hour_of_day": float(token.joined_at.hour),
        "day_of_week": float(token.joined_at.weekday()),
        "service_code_id": float(encode_service_code(service.code_prefix)),
    }


async def build_training_dataframe(
    db: AsyncSession, organization_id: UUID
) -> pd.DataFrame:
    """Build chronological supervised training dataset for a single organization."""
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
        target_wait = (
            token.service_started_at - token.joined_at
        ).total_seconds() / 60.0

        skipped_before = exists(
            select(QueueEvent.id).where(
                QueueEvent.queue_token_id == QueueToken.id,
                QueueEvent.event_type == QueueEventType.TOKEN_SKIPPED,
                QueueEvent.created_at <= token.joined_at,
            )
        )

        waiting_ahead = (
            await db.execute(
                select(func.count(QueueToken.id)).where(
                    QueueToken.queue_id == queue.id,
                    QueueToken.joined_at < token.joined_at,
                    (
                        QueueToken.service_started_at.is_(None)
                        | (QueueToken.service_started_at > token.joined_at)
                    ),
                    (
                        QueueToken.cancelled_at.is_(None)
                        | (QueueToken.cancelled_at > token.joined_at)
                    ),
                    ~skipped_before,
                )
            )
        ).scalar_one()

        hist_avg, recent_avg = await _get_service_duration_stats(
            db, organization_id, service.id, before_time=token.joined_at
        )
        est = float(service.estimated_service_minutes)
        hist_val = hist_avg if hist_avg is not None else est
        recent_val = recent_avg if recent_avg is not None else hist_val
        workload = float(waiting_ahead) * float(hist_val)

        records.append(
            {
                "waiting_ahead": float(waiting_ahead),
                "estimated_service_minutes": est,
                "hist_avg_duration_minutes": float(hist_val),
                "recent_avg_duration_minutes": float(recent_val),
                "queue_workload": workload,
                "hour_of_day": float(token.joined_at.hour),
                "day_of_week": float(token.joined_at.weekday()),
                "service_code_id": float(encode_service_code(service.code_prefix)),
                "target_wait_minutes": float(target_wait),
            }
        )

    return pd.DataFrame(records)
