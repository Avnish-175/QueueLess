"""Authenticated WebSocket endpoints for customer tokens and staff organizations."""
import asyncio
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import decode_access_token
from app.db.session import AsyncSessionLocal
from app.models.organization import (
    Counter,
    MembershipRole,
    OrganizationMembership,
)
from app.models.queue import QueueToken
from app.models.user import User
from app.realtime.ws_manager import ws_manager

router = APIRouter(prefix="/ws", tags=["WebSockets"])
AUTH_TIMEOUT_SECONDS = 10.0


async def _authenticate_ws(websocket: WebSocket) -> User | None:
    """Authenticate the first WebSocket frame using the existing access JWT."""
    try:
        payload = await asyncio.wait_for(
            websocket.receive_json(), timeout=AUTH_TIMEOUT_SECONDS
        )
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("type") != "auth":
        return None
    raw_token = payload.get("token")
    if not isinstance(raw_token, str):
        return None
    user_id = decode_access_token(raw_token)
    if user_id is None:
        return None
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None or not user.is_active:
            return None
        return user


async def _verify_token_owner(db: AsyncSession, token_id: UUID, user_id: UUID) -> bool:
    result = await db.execute(
        select(QueueToken.id).where(
            QueueToken.id == token_id, QueueToken.customer_id == user_id
        )
    )
    return result.scalar_one_or_none() is not None


@router.websocket("/tokens/{token_id}")
async def token_updates_ws(websocket: WebSocket, token_id: UUID) -> None:
    """Customer stream restricted to the authenticated token owner."""
    await websocket.accept()
    user = await _authenticate_ws(websocket)
    if user is None:
        await websocket.close(code=4001, reason="Authentication failed.")
        return
    async with AsyncSessionLocal() as db:
        is_owner = await _verify_token_owner(db, token_id, user.id)
    if not is_owner:
        await websocket.close(code=4003, reason="Not authorized for this token.")
        return
    channel = ws_manager.token_channel(token_id)
    ws_manager.subscribe(channel, websocket)
    await websocket.send_json({"event": "connected", "token_id": str(token_id)})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.unsubscribe(channel, websocket)


@router.websocket("/organizations/{org_id}")
async def org_updates_ws(websocket: WebSocket, org_id: UUID) -> None:
    """Organization stream; non-admin staff only receive assigned-counter events."""
    await websocket.accept()
    user = await _authenticate_ws(websocket)
    if user is None:
        await websocket.close(code=4001, reason="Authentication failed.")
        return
    async with AsyncSessionLocal() as db:
        membership_result = await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.is_active.is_(True),
            )
        )
        membership = membership_result.scalar_one_or_none()
        if membership is None:
            await websocket.close(code=4003, reason="Not authorized for this organization.")
            return
        if membership.role == MembershipRole.ADMIN:
            allowed_counter_ids = None
        else:
            counters_result = await db.execute(
                select(Counter.id).where(
                    Counter.organization_id == org_id,
                    Counter.assigned_staff_id == user.id,
                )
            )
            allowed_counter_ids = {str(row[0]) for row in counters_result.all()}

    channel = ws_manager.org_channel(org_id)
    ws_manager.subscribe(channel, websocket, allowed_counter_ids=allowed_counter_ids)
    await websocket.send_json({"event": "connected", "organization_id": str(org_id)})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.unsubscribe(channel, websocket)
