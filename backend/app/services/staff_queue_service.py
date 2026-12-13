"""Transaction-safe staff queue and token processing operations."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.models.organization import (
    Counter,
    CounterStatus,
    MembershipRole,
    Organization,
    OrganizationMembership,
    Service,
)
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
from app.services.queue_service import _get_business_date


async def _get_locked_org_token(
    db: AsyncSession, org_id: UUID, token_id: UUID
) -> tuple[QueueToken, Queue]:
    """Fetch and lock a QueueToken, verifying it belongs to the target organization."""
    stmt = (
        select(QueueToken, Queue)
        .join(Queue, QueueToken.queue_id == Queue.id)
        .where(
            QueueToken.id == token_id,
            Queue.organization_id == org_id,
        )
        .with_for_update(of=QueueToken)
    )
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token not found in this organization.",
        )
    return row


async def _assert_counter_open_locked(
    db: AsyncSession,
    counter_id: UUID,
    org_id: UUID,
    membership: OrganizationMembership,
) -> Counter:
    """Lock a counter row, verify staff authorization, and verify it is open."""
    result = await db.execute(
        select(Counter)
        .where(Counter.id == counter_id, Counter.organization_id == org_id)
        .with_for_update()
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Counter not found in this organization.",
        )
    if (
        membership.role != MembershipRole.ADMIN
        and counter.assigned_staff_id != membership.user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to operate this counter.",
        )
    if counter.status != CounterStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Counter is currently '{counter.status.value}' and must be open.",
        )
    return counter


async def _assert_counter_authorized(
    db: AsyncSession,
    counter_id: UUID,
    org_id: UUID,
    membership: OrganizationMembership,
) -> None:
    """Verify staff is authorized to operate the token's assigned counter."""
    if membership.role == MembershipRole.ADMIN:
        return
    result = await db.execute(
        select(Counter.assigned_staff_id).where(
            Counter.id == counter_id, Counter.organization_id == org_id
        )
    )
    assigned_staff_id = result.scalar_one_or_none()
    if assigned_staff_id != membership.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to operate this counter.",
        )


async def call_next_token(
    db: AsyncSession,
    org_id: UUID,
    counter_id: UUID,
    membership: OrganizationMembership,
) -> QueueToken:
    """Atomically call the next waiting token for the counter's primary service."""
    counter = await _assert_counter_open_locked(db, counter_id, org_id, membership)
    if counter.primary_service_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Counter has no primary service assigned.",
        )

    active_at_counter = await db.execute(
        select(QueueToken.id).where(
            QueueToken.counter_id == counter.id,
            QueueToken.status.in_((TokenStatus.CALLED, TokenStatus.SERVING)),
        )
    )
    if active_at_counter.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Counter already has an active token being called or served.",
        )

    org = (
        await db.execute(select(Organization).where(Organization.id == org_id))
    ).scalar_one_or_none()
    if org is None or not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found or inactive.",
        )

    business_date = _get_business_date(org.timezone)
    queue = (
        await db.execute(
            select(Queue).where(
                Queue.organization_id == org_id,
                Queue.service_id == counter.primary_service_id,
                Queue.queue_date == business_date,
            )
        )
    ).scalar_one_or_none()
    if queue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active queue found for this counter's service today.",
        )
    if queue.status != QueueStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Queue is currently '{queue.status.value}'.",
        )

    token = (
        await db.execute(
            select(QueueToken)
            .where(
                QueueToken.queue_id == queue.id,
                QueueToken.status == TokenStatus.WAITING,
            )
            .order_by(QueueToken.token_number.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
    ).scalar_one_or_none()

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No waiting tokens in the queue.",
        )

    now = utc_now()
    previous_status = token.status.value
    token.status = TokenStatus.CALLED
    token.counter_id = counter.id
    token.called_at = now

    db.add(
        QueueEvent(
            queue_token_id=token.id,
            event_type=QueueEventType.TOKEN_CALLED,
            previous_status=previous_status,
            new_status=TokenStatus.CALLED.value,
            performed_by=membership.user_id,
            metadata_json={
                "counter_id": str(counter.id),
                "counter_name": counter.name,
            },
        )
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent token assignment conflict. Please retry.",
        ) from exc

    await db.refresh(token)
    await publish_queue_event(
        event_type="token_called",
        organization_id=org_id,
        queue_id=queue.id,
        token_id=token.id,
        data={
            "token_code": token.token_code,
            "counter_id": str(counter.id),
            "counter_name": counter.name,
        },
    )
    await publish_queue_event(
        event_type="queue_updated",
        organization_id=org_id,
        queue_id=queue.id,
        notify_token=False,
        data={"status": queue.status.value},
    )
    await publish_waiting_positions(db, queue.id, org_id)
    return token


async def start_service(
    db: AsyncSession,
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership,
) -> QueueToken:
    """Transition a called token to serving."""
    token, _queue = await _get_locked_org_token(db, org_id, token_id)
    if token.status != TokenStatus.CALLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot start service for token in '{token.status.value}' status.",
        )

    if token.counter_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Token is not assigned to a counter.",
        )
    await _assert_counter_open_locked(db, token.counter_id, org_id, membership)

    now = utc_now()
    previous_status = token.status.value
    token.status = TokenStatus.SERVING
    token.service_started_at = now

    db.add(
        QueueEvent(
            queue_token_id=token.id,
            event_type=QueueEventType.SERVICE_STARTED,
            previous_status=previous_status,
            new_status=TokenStatus.SERVING.value,
            performed_by=membership.user_id,
            metadata_json=(
                {"counter_id": str(token.counter_id)} if token.counter_id else None
            ),
        )
    )
    await db.commit()
    await db.refresh(token)
    await publish_queue_event(
        event_type="service_started",
        organization_id=org_id,
        queue_id=token.queue_id,
        token_id=token.id,
        data={
            "token_code": token.token_code,
            "status": token.status.value,
            "counter_id": str(token.counter_id) if token.counter_id else None,
        },
    )
    return token


async def complete_service(
    db: AsyncSession,
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership,
) -> QueueToken:
    """Transition a serving token to served."""
    token, _queue = await _get_locked_org_token(db, org_id, token_id)
    if token.status != TokenStatus.SERVING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot complete service for token in '{token.status.value}' status.",
        )

    if token.counter_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Token is not assigned to a counter.",
        )
    await _assert_counter_authorized(db, token.counter_id, org_id, membership)

    now = utc_now()
    previous_status = token.status.value
    token.status = TokenStatus.SERVED
    token.completed_at = now

    db.add(
        QueueEvent(
            queue_token_id=token.id,
            event_type=QueueEventType.SERVICE_COMPLETED,
            previous_status=previous_status,
            new_status=TokenStatus.SERVED.value,
            performed_by=membership.user_id,
            metadata_json=(
                {"counter_id": str(token.counter_id)} if token.counter_id else None
            ),
        )
    )
    await db.commit()
    await db.refresh(token)
    await publish_queue_event(
        event_type="service_completed",
        organization_id=org_id,
        queue_id=token.queue_id,
        token_id=token.id,
        data={
            "token_code": token.token_code,
            "status": token.status.value,
            "counter_id": str(token.counter_id) if token.counter_id else None,
        },
    )
    await publish_queue_event(
        event_type="queue_updated",
        organization_id=org_id,
        queue_id=token.queue_id,
        notify_token=False,
        data={"status": "queue_updated"},
    )
    return token


async def skip_token(
    db: AsyncSession,
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership,
) -> QueueToken:
    """Skip an eligible waiting or called token."""
    token, _queue = await _get_locked_org_token(db, org_id, token_id)
    if token.status not in (TokenStatus.WAITING, TokenStatus.CALLED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot skip token in '{token.status.value}' status.",
        )

    if token.counter_id is not None:
        await _assert_counter_authorized(db, token.counter_id, org_id, membership)
    elif membership.role != MembershipRole.ADMIN:
        assigned_service_counter = await db.execute(
            select(Counter.id).where(
                Counter.organization_id == org_id,
                Counter.primary_service_id == _queue.service_id,
                Counter.assigned_staff_id == membership.user_id,
            ).limit(1)
        )
        if assigned_service_counter.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to a counter for this token's service.",
            )

    previous_status = token.status.value
    token.status = TokenStatus.SKIPPED

    db.add(
        QueueEvent(
            queue_token_id=token.id,
            event_type=QueueEventType.TOKEN_SKIPPED,
            previous_status=previous_status,
            new_status=TokenStatus.SKIPPED.value,
            performed_by=membership.user_id,
            metadata_json=(
                {"counter_id": str(token.counter_id)} if token.counter_id else None
            ),
        )
    )
    await db.commit()
    await db.refresh(token)
    await publish_queue_event(
        event_type="token_skipped",
        organization_id=org_id,
        queue_id=token.queue_id,
        token_id=token.id,
        data={
            "token_code": token.token_code,
            "status": token.status.value,
            "counter_id": str(token.counter_id) if token.counter_id else None,
        },
        notify_org=token.counter_id is not None,
    )
    await publish_queue_event(
        event_type="queue_updated",
        organization_id=org_id,
        queue_id=token.queue_id,
        notify_token=False,
        data={"status": "queue_updated"},
    )
    await publish_waiting_positions(db, token.queue_id, org_id)
    return token


async def recall_token(
    db: AsyncSession,
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership,
) -> QueueToken:
    """Recall a previously called token, recording a separate recall event."""
    token, _queue = await _get_locked_org_token(db, org_id, token_id)
    if token.status != TokenStatus.CALLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot recall token in '{token.status.value}' status.",
        )

    if token.counter_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Token is not assigned to a counter.",
        )
    await _assert_counter_open_locked(db, token.counter_id, org_id, membership)

    token.called_at = utc_now()
    db.add(
        QueueEvent(
            queue_token_id=token.id,
            event_type=QueueEventType.TOKEN_RECALLED,
            previous_status=TokenStatus.CALLED.value,
            new_status=TokenStatus.CALLED.value,
            performed_by=membership.user_id,
            metadata_json=(
                {"counter_id": str(token.counter_id)} if token.counter_id else None
            ),
        )
    )
    await db.commit()
    await db.refresh(token)
    await publish_queue_event(
        event_type="token_recalled",
        organization_id=org_id,
        queue_id=token.queue_id,
        token_id=token.id,
        data={
            "token_code": token.token_code,
            "status": token.status.value,
            "counter_id": str(token.counter_id) if token.counter_id else None,
        },
    )
    return token


async def get_staff_queue_snapshot(
    db: AsyncSession,
    org_id: UUID,
    membership: OrganizationMembership,
) -> dict:
    """Return today's active tokens and waiting queues visible to this membership."""
    org = (
        await db.execute(select(Organization).where(Organization.id == org_id))
    ).scalar_one_or_none()
    if org is None or not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found or inactive.",
        )

    counter_stmt = select(Counter).where(Counter.organization_id == org_id)
    if membership.role != MembershipRole.ADMIN:
        counter_stmt = counter_stmt.where(
            Counter.assigned_staff_id == membership.user_id
        )
    counters = (await db.execute(counter_stmt.order_by(Counter.name))).scalars().all()
    counter_ids = [counter.id for counter in counters]
    service_ids = list({counter.primary_service_id for counter in counters})

    queue_rows = []
    if service_ids:
        queue_rows = (
            await db.execute(
                select(Queue, Service.name)
                .join(Service, Service.id == Queue.service_id)
                .where(
                    Queue.organization_id == org_id,
                    Queue.service_id.in_(service_ids),
                    Queue.queue_date == _get_business_date(org.timezone),
                )
                .order_by(Service.name)
            )
        ).all()

    active_by_counter: dict[UUID, QueueToken] = {}
    queue_ids = [queue.id for queue, _service_name in queue_rows]
    if counter_ids and queue_ids:
        active_tokens = (
            await db.execute(
                select(QueueToken)
                .where(
                    QueueToken.counter_id.in_(counter_ids),
                    QueueToken.queue_id.in_(queue_ids),
                    QueueToken.status.in_((TokenStatus.CALLED, TokenStatus.SERVING)),
                )
                .order_by(QueueToken.called_at.desc())
            )
        ).scalars().all()
        for token in active_tokens:
            active_by_counter.setdefault(token.counter_id, token)

    queue_snapshots = []
    for queue, service_name in queue_rows:
        waiting_count = (
            await db.execute(
                select(func.count(QueueToken.id)).where(
                    QueueToken.queue_id == queue.id,
                    QueueToken.status == TokenStatus.WAITING,
                )
            )
        ).scalar_one()
        waiting_tokens = (
            await db.execute(
                select(QueueToken)
                .where(
                    QueueToken.queue_id == queue.id,
                    QueueToken.status == TokenStatus.WAITING,
                )
                .order_by(QueueToken.token_number.asc())
                .limit(20)
            )
        ).scalars().all()
        queue_snapshots.append(
            {
                "queue_id": queue.id,
                "service_id": queue.service_id,
                "service_name": service_name,
                "status": queue.status.value,
                "waiting_count": waiting_count,
                "waiting_tokens": waiting_tokens,
            }
        )

    return {
        "counters": [
            {
                "counter_id": counter.id,
                "active_token": active_by_counter.get(counter.id),
            }
            for counter in counters
        ],
        "queues": queue_snapshots,
    }
