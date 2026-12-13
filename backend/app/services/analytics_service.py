"""Organization-scoped analytics computed from PostgreSQL queue records."""
from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import HTTPException, status
from sqlalchemy import case, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.organization import Organization, Counter, CounterStatus
from app.models.queue import Queue, QueueToken, TokenStatus
from app.schemas.analytics import AnalyticsSummaryResponse, DailyAnalyticsPoint, HistoricalAnalyticsResponse

def _bounds(day: date, timezone_name: str):
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=500, detail="The organization's timezone configuration is invalid.") from exc
    return (datetime.combine(day, time.min, tzinfo=zone),
            datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone))

async def _organization(db: AsyncSession, org_id: UUID):
    org = (await db.execute(select(Organization).where(
        Organization.id == org_id, Organization.is_active.is_(True)
    ))).scalar_one_or_none()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found or inactive.")
    return org

def _durations():
    wait = extract("epoch", QueueToken.service_started_at - QueueToken.joined_at) / 60.0
    service = extract("epoch", QueueToken.completed_at - QueueToken.service_started_at) / 60.0
    return wait, service

async def get_analytics_summary(db: AsyncSession, organization_id: UUID):
    org = await _organization(db, organization_id)
    try:
        today = datetime.now(ZoneInfo(org.timezone)).date()
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=500, detail="The organization's timezone configuration is invalid.") from exc
    start, end = _bounds(today, org.timezone)
    wait, duration = _durations()
    row = (await db.execute(select(
        func.count(QueueToken.id).label("total"),
        func.count(case((QueueToken.status == TokenStatus.WAITING, 1))).label("waiting"),
        func.count(case((QueueToken.status == TokenStatus.CALLED, 1))).label("called"),
        func.count(case((QueueToken.status == TokenStatus.SERVING, 1))).label("serving"),
        func.count(case((QueueToken.status == TokenStatus.SERVED, 1))).label("served"),
        func.count(case((QueueToken.status == TokenStatus.SKIPPED, 1))).label("skipped"),
        func.count(case((QueueToken.status == TokenStatus.CANCELLED, 1))).label("cancelled"),
        func.avg(case((QueueToken.service_started_at.is_not(None) & (QueueToken.service_started_at >= QueueToken.joined_at), wait))).label("avg_wait"),
        func.avg(case((QueueToken.completed_at.is_not(None) & QueueToken.service_started_at.is_not(None) & (QueueToken.completed_at >= QueueToken.service_started_at), duration))).label("avg_service"),
    ).select_from(QueueToken).join(Queue, QueueToken.queue_id == Queue.id).where(
        Queue.organization_id == organization_id,
        QueueToken.joined_at >= start, QueueToken.joined_at < end
    ))).one()
    counters = (await db.execute(select(
        func.count(Counter.id),
        func.count(case((Counter.status == CounterStatus.OPEN, 1)))
    ).where(Counter.organization_id == organization_id))).one()
    return AnalyticsSummaryResponse(
        organization_id=organization_id, date=today,
        total_tokens=int(row.total or 0), waiting=int(row.waiting or 0),
        called=int(row.called or 0), serving=int(row.serving or 0),
        served=int(row.served or 0), skipped=int(row.skipped or 0),
        cancelled=int(row.cancelled or 0),
        average_wait_minutes=round(float(row.avg_wait), 2) if row.avg_wait is not None else None,
        average_service_minutes=round(float(row.avg_service), 2) if row.avg_service is not None else None,
        active_counters=int(counters[1] or 0), total_counters=int(counters[0] or 0)
    )

async def get_historical_analytics(db: AsyncSession, organization_id: UUID, from_date: date, to_date: date):
    if from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be on or before to_date.")
    if (to_date - from_date).days > 89:
        raise HTTPException(status_code=422, detail="Historical analytics range cannot exceed 90 days.")
    org = await _organization(db, organization_id)
    start, _ = _bounds(from_date, org.timezone)
    _, end = _bounds(to_date, org.timezone)
    wait, duration = _durations()
    rows = (await db.execute(select(
        Queue.queue_date.label("day"),
        func.count(QueueToken.id).label("total"),
        func.count(case((QueueToken.status == TokenStatus.SERVED, 1))).label("served"),
        func.count(case((QueueToken.status == TokenStatus.SKIPPED, 1))).label("skipped"),
        func.count(case((QueueToken.status == TokenStatus.CANCELLED, 1))).label("cancelled"),
        func.avg(case((QueueToken.service_started_at.is_not(None) & (QueueToken.service_started_at >= QueueToken.joined_at), wait))).label("avg_wait"),
        func.avg(case((QueueToken.completed_at.is_not(None) & QueueToken.service_started_at.is_not(None) & (QueueToken.completed_at >= QueueToken.service_started_at), duration))).label("avg_service"),
    ).select_from(QueueToken).join(Queue, QueueToken.queue_id == Queue.id).where(
        Queue.organization_id == organization_id,
        QueueToken.joined_at >= start, QueueToken.joined_at < end
    ).group_by(Queue.queue_date).order_by(Queue.queue_date))).all()
    indexed = {r.day: r for r in rows}
    points = []
    day = from_date
    while day <= to_date:
        r = indexed.get(day)
        points.append(DailyAnalyticsPoint(
            date=day, total_tokens=int(r.total or 0) if r else 0,
            served=int(r.served or 0) if r else 0,
            skipped=int(r.skipped or 0) if r else 0,
            cancelled=int(r.cancelled or 0) if r else 0,
            average_wait_minutes=round(float(r.avg_wait), 2) if r and r.avg_wait is not None else None,
            average_service_minutes=round(float(r.avg_service), 2) if r and r.avg_service is not None else None
        ))
        day += timedelta(days=1)
    return HistoricalAnalyticsResponse(organization_id=organization_id, from_date=from_date, to_date=to_date, days=points)
