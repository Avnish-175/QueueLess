"""Real-time event publisher invoked after successful database commits."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.models.queue import QueueToken, TokenStatus
from app.realtime.redis_manager import redis_manager
from app.realtime.ws_manager import WebSocketManager


def _build_envelope(
    event_type: str,
    organization_id: UUID,
    queue_id: UUID,
    token_id: UUID | None = None,
    data: dict | None = None,
) -> dict:
    return {
        "event": event_type,
        "timestamp": utc_now().isoformat(),
        "organization_id": str(organization_id),
        "queue_id": str(queue_id),
        "token_id": str(token_id) if token_id else None,
        "data": data or {},
    }


async def publish_queue_event(
    event_type: str,
    organization_id: UUID,
    queue_id: UUID,
    token_id: UUID | None = None,
    data: dict | None = None,
    notify_org: bool = True,
    notify_token: bool = True,
) -> None:
    """Publish a queue/token event to the relevant Redis Pub/Sub channels."""
    envelope = _build_envelope(
        event_type=event_type,
        organization_id=organization_id,
        queue_id=queue_id,
        token_id=token_id,
        data=data,
    )
    if notify_org:
        await redis_manager.publish(
            WebSocketManager.org_channel(organization_id), envelope
        )
    if notify_token and token_id is not None:
        await redis_manager.publish(
            WebSocketManager.token_channel(token_id), envelope
        )


async def publish_waiting_positions(
    db: AsyncSession, queue_id: UUID, organization_id: UUID
) -> None:
    """Recalculate waiting positions and notify each waiting token's channel."""
    result = await db.execute(
        select(QueueToken.id, QueueToken.token_code)
        .where(
            QueueToken.queue_id == queue_id,
            QueueToken.status == TokenStatus.WAITING,
        )
        .order_by(QueueToken.token_number.asc())
    )
    waiting_tokens = result.all()
    total_waiting = len(waiting_tokens)

    for idx, (token_id, token_code) in enumerate(waiting_tokens, start=1):
        envelope = _build_envelope(
            event_type="queue_position_updated",
            organization_id=organization_id,
            queue_id=queue_id,
            token_id=token_id,
            data={
                "token_code": token_code,
                "position": idx,
                "total_waiting": total_waiting,
            },
        )
        await redis_manager.publish(
            WebSocketManager.token_channel(token_id), envelope
        )
