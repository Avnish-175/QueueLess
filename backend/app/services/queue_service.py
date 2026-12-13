"""Transaction-safe queue engine and customer token operations."""

from bisect import bisect_left
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.models.organization import Organization, OrganizationMembership, Service
from app.models.queue import (
    Queue,
    QueueEvent,
    QueueEventType,
    QueueStatus,
    QueueToken,
    TokenStatus,
)
from app.realtime.event_publisher import (
    publish_queue_event,
    publish_waiting_positions,
)
from app.schemas.queue import (
    QueueServiceSummary,
    QueueStatusResponse,
    TokenCancelResponse,
    TokenDetailResponse,
    TokenResponse,
)

ACTIVE_TOKEN_STATUSES = (
    TokenStatus.WAITING,
    TokenStatus.CALLED,
    TokenStatus.SERVING,
)


def _get_business_date(timezone_name: str) -> date:
    """Return the current date in the organization's configured timezone."""
    try:
        tz = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        # Never silently use UTC: that could allocate a token to the wrong
        # business-day queue for an organization with invalid timezone data.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The organization's timezone configuration is invalid.",
        ) from exc
    return datetime.now(tz).date()


async def _calculate_waiting_position(
    db: AsyncSession, queue_id: UUID, token: QueueToken
) -> int | None:
    """Calculate 1-based waiting position dynamically. Returns None if not waiting."""
    if token.status != TokenStatus.WAITING:
        return None
    result = await db.execute(
        select(func.count(QueueToken.id)).where(
            QueueToken.queue_id == queue_id,
            QueueToken.status == TokenStatus.WAITING,
            QueueToken.token_number < token.token_number,
        )
    )
    ahead_count = result.scalar_one()
    return 1 + ahead_count


async def _get_or_create_locked_queue(
    db: AsyncSession,
    organization_id: UUID,
    service_id: UUID,
    business_date: date,
) -> Queue:
    """Fetch and lock the queue row with SELECT FOR UPDATE, creating it safely if missing."""
    stmt = (
        select(Queue)
        .where(
            Queue.organization_id == organization_id,
            Queue.service_id == service_id,
            Queue.queue_date == business_date,
        )
        .with_for_update()
    )
    result = await db.execute(stmt)
    queue = result.scalar_one_or_none()
    if queue is not None:
        return queue

    try:
        async with db.begin_nested():
            queue = Queue(
                organization_id=organization_id,
                service_id=service_id,
                queue_date=business_date,
                status=QueueStatus.OPEN,
                last_token_number=0,
            )
            db.add(queue)
            await db.flush()
    except IntegrityError:
        # Another concurrent request created the queue first. The savepoint
        # keeps the outer transaction usable so we can fetch and lock that row.
        pass

    result = await db.execute(stmt)
    queue = result.scalar_one()
    return queue


async def join_queue(
    db: AsyncSession,
    customer_id: UUID,
    organization_id: UUID,
    service_id: UUID,
) -> TokenResponse:
    """Join a service queue and generate a sequential digital token."""
    org_res = await db.execute(
        select(Organization).where(
            Organization.id == organization_id,
            Organization.is_active.is_(True),
        )
    )
    org = org_res.scalar_one_or_none()
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found or inactive.",
        )

    svc_res = await db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.organization_id == organization_id,
        )
    )
    service = svc_res.scalar_one_or_none()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found for this organization.",
        )
    if not service.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Service is currently inactive.",
        )

    business_date = _get_business_date(org.timezone)
    queue = await _get_or_create_locked_queue(
        db, organization_id, service_id, business_date
    )

    if queue.status != QueueStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Queue is currently {queue.status.value}.",
        )

    existing_active = await db.execute(
        select(QueueToken.id).where(
            QueueToken.queue_id == queue.id,
            QueueToken.customer_id == customer_id,
            QueueToken.status.in_(ACTIVE_TOKEN_STATUSES),
        )
    )
    if existing_active.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already hold an active token for this service today.",
        )

    next_number = queue.last_token_number + 1
    queue.last_token_number = next_number
    token_code = f"{service.code_prefix}{next_number:03d}"

    token = QueueToken(
        queue_id=queue.id,
        customer_id=customer_id,
        token_number=next_number,
        token_code=token_code,
        status=TokenStatus.WAITING,
        joined_at=utc_now(),
    )
    db.add(token)
    await db.flush()

    event = QueueEvent(
        queue_token_id=token.id,
        event_type=QueueEventType.TOKEN_CREATED,
        previous_status=None,
        new_status=TokenStatus.WAITING.value,
        performed_by=customer_id,
        metadata_json={"token_code": token_code},
    )
    db.add(event)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to join queue due to a concurrent active token.",
        ) from exc

    await db.refresh(token)
    position = await _calculate_waiting_position(db, queue.id, token)

    await publish_queue_event(
        event_type="token_joined",
        organization_id=organization_id,
        queue_id=queue.id,
        token_id=token.id,
        data={"token_code": token.token_code, "status": token.status.value},
    )
    await publish_queue_event(
        event_type="queue_updated",
        organization_id=organization_id,
        queue_id=queue.id,
        notify_token=False,
        data={"status": queue.status.value},
    )
    await publish_waiting_positions(db, queue.id, organization_id)

    return TokenResponse(
        id=token.id,
        queue_id=token.queue_id,
        token_number=token.token_number,
        token_code=token.token_code,
        status=token.status,
        position=position,
        joined_at=token.joined_at,
    )


async def get_my_active_tokens(
    db: AsyncSession, customer_id: UUID
) -> list[TokenDetailResponse]:
    """Return all active tokens for the authenticated customer."""
    stmt = (
        select(QueueToken, Queue, Service)
        .join(Queue, QueueToken.queue_id == Queue.id)
        .join(Service, Queue.service_id == Service.id)
        .where(
            QueueToken.customer_id == customer_id,
            QueueToken.status.in_(ACTIVE_TOKEN_STATUSES),
        )
        .order_by(QueueToken.joined_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    if not rows:
        return []

    waiting_queue_ids = [
        queue.id for token, queue, _svc in rows if token.status == TokenStatus.WAITING
    ]
    waiting_numbers_by_queue: dict[UUID, list[int]] = {}
    if waiting_queue_ids:
        wq_rows = (
            await db.execute(
                select(QueueToken.queue_id, QueueToken.token_number)
                .where(
                    QueueToken.queue_id.in_(waiting_queue_ids),
                    QueueToken.status == TokenStatus.WAITING,
                )
                .order_by(QueueToken.token_number.asc())
            )
        ).all()
        for q_id, t_num in wq_rows:
            waiting_numbers_by_queue.setdefault(q_id, []).append(t_num)

    results: list[TokenDetailResponse] = []
    for token, queue, service in rows:
        if token.status == TokenStatus.WAITING:
            nums = waiting_numbers_by_queue.get(queue.id, [])
            pos = 1 + bisect_left(nums, token.token_number)
        else:
            pos = None
        results.append(
            TokenDetailResponse(
                id=token.id,
                queue_id=token.queue_id,
                organization_id=queue.organization_id,
                service_id=queue.service_id,
                service_name=service.name,
                token_number=token.token_number,
                token_code=token.token_code,
                status=token.status,
                position=pos,
                joined_at=token.joined_at,
                called_at=token.called_at,
                service_started_at=token.service_started_at,
                completed_at=token.completed_at,
                cancelled_at=token.cancelled_at,
            )
        )
    return results


async def get_token_details(
    db: AsyncSession, token_id: UUID, requester_id: UUID
) -> TokenDetailResponse:
    """Return token details if requester owns it or is active staff/admin in the org."""
    stmt = (
        select(QueueToken, Queue, Service)
        .join(Queue, QueueToken.queue_id == Queue.id)
        .join(Service, Queue.service_id == Service.id)
        .where(QueueToken.id == token_id)
    )
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token not found.",
        )

    token, queue, service = row
    if token.customer_id != requester_id:
        membership = await db.execute(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == requester_id,
                OrganizationMembership.organization_id == queue.organization_id,
                OrganizationMembership.is_active.is_(True),
            )
        )
        if membership.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view this token.",
            )

    pos = await _calculate_waiting_position(db, queue.id, token)
    return TokenDetailResponse(
        id=token.id,
        queue_id=token.queue_id,
        organization_id=queue.organization_id,
        service_id=queue.service_id,
        service_name=service.name,
        token_number=token.token_number,
        token_code=token.token_code,
        status=token.status,
        position=pos,
        joined_at=token.joined_at,
        called_at=token.called_at,
        service_started_at=token.service_started_at,
        completed_at=token.completed_at,
        cancelled_at=token.cancelled_at,
    )


async def cancel_token(
    db: AsyncSession, token_id: UUID, customer_id: UUID
) -> TokenCancelResponse:
    """Cancel an eligible waiting token owned by the customer."""
    result = await db.execute(
        select(QueueToken)
        .where(QueueToken.id == token_id)
        .with_for_update()
    )
    token = result.scalar_one_or_none()
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token not found.",
        )

    if token.customer_id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own tokens.",
        )

    if token.status != TokenStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel token with status '{token.status.value}'.",
        )

    now = utc_now()
    previous_status = token.status.value
    token.status = TokenStatus.CANCELLED
    token.cancelled_at = now

    event = QueueEvent(
        queue_token_id=token.id,
        event_type=QueueEventType.TOKEN_CANCELLED,
        previous_status=previous_status,
        new_status=TokenStatus.CANCELLED.value,
        performed_by=customer_id,
    )
    db.add(event)
    await db.commit()
    await db.refresh(token)

    queue = (
        await db.execute(select(Queue).where(Queue.id == token.queue_id))
    ).scalar_one()
    await publish_queue_event(
        event_type="queue_updated",
        organization_id=queue.organization_id,
        queue_id=queue.id,
        token_id=token.id,
        data={"token_code": token.token_code, "status": token.status.value},
    )
    await publish_waiting_positions(db, queue.id, queue.organization_id)

    return TokenCancelResponse(
        id=token.id,
        token_code=token.token_code,
        status=token.status,
        cancelled_at=token.cancelled_at,
    )


async def get_queue_status(
    db: AsyncSession, queue_id: UUID, customer_id: UUID
) -> QueueStatusResponse:
    """Return queue status, waiting count, and the customer's position if active."""
    row = (
        await db.execute(
            select(Queue, Service)
            .join(Service, Queue.service_id == Service.id)
            .where(Queue.id == queue_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Queue not found.",
        )

    queue, service = row
    total_waiting = (
        await db.execute(
            select(func.count(QueueToken.id)).where(
                QueueToken.queue_id == queue.id,
                QueueToken.status == TokenStatus.WAITING,
            )
        )
    ).scalar_one()

    my_token = (
        await db.execute(
            select(QueueToken).where(
                QueueToken.queue_id == queue.id,
                QueueToken.customer_id == customer_id,
                QueueToken.status.in_(ACTIVE_TOKEN_STATUSES),
            )
        )
    ).scalar_one_or_none()

    my_position = None
    if my_token is not None:
        my_position = await _calculate_waiting_position(db, queue.id, my_token)

    return QueueStatusResponse(
        queue_id=queue.id,
        organization_id=queue.organization_id,
        queue_date=queue.queue_date,
        status=queue.status,
        service=QueueServiceSummary(
            id=service.id,
            name=service.name,
            code_prefix=service.code_prefix,
            estimated_service_minutes=service.estimated_service_minutes,
        ),
        total_waiting=total_waiting,
        my_token_number=my_token.token_number if my_token else None,
        my_token_code=my_token.token_code if my_token else None,
        my_position=my_position,
    )
