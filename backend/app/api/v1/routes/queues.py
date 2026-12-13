"""Customer queue joining, token tracking, and cancellation routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_customer
from app.db.session import get_db
from app.models.user import User
from app.schemas.queue import (
    ActiveTokenListResponse,
    QueueJoinRequest,
    QueueStatusResponse,
    TokenCancelResponse,
    TokenDetailResponse,
    TokenResponse,
)
from app.services import queue_service

router = APIRouter(prefix="/queues", tags=["Queues"])


@router.post(
    "/join",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def join_queue(
    payload: QueueJoinRequest,
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Join a service queue and receive a sequential digital token."""
    return await queue_service.join_queue(
        db=db,
        customer_id=current_user.id,
        organization_id=payload.organization_id,
        service_id=payload.service_id,
    )


@router.get("/my-tokens", response_model=ActiveTokenListResponse)
async def get_my_tokens(
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """List the authenticated customer's active tokens."""
    tokens = await queue_service.get_my_active_tokens(db, current_user.id)
    return ActiveTokenListResponse(tokens=tokens)


@router.get("/tokens/{token_id}", response_model=TokenDetailResponse)
async def get_token_details(
    token_id: UUID,
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve token details (owner or active org staff/admin only)."""
    return await queue_service.get_token_details(db, token_id, current_user.id)


@router.post("/tokens/{token_id}/cancel", response_model=TokenCancelResponse)
async def cancel_token(
    token_id: UUID,
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Cancel an eligible waiting token owned by the authenticated customer."""
    return await queue_service.cancel_token(db, token_id, current_user.id)


@router.get("/{queue_id}/status", response_model=QueueStatusResponse)
async def get_queue_status(
    queue_id: UUID,
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get live queue status, waiting count, and customer's position if active."""
    return await queue_service.get_queue_status(db, queue_id, current_user.id)
